#include "cc1101.h"

#include <cstring>

#include <driver/spi_master.h>
#include <esp_log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

namespace cc1101 {

static const char *TAG = "cc1101";

static spi_device_handle_t s_spi = nullptr;
static bool s_ok = false;
static uint16_t s_chip_id = 0;

// Command strobes
constexpr uint8_t SRES = 0x30, SRX = 0x34, SIDLE = 0x36;
// Status registers (read with the burst bit set)
constexpr uint8_t PARTNUM = 0x30, VERSION = 0x31, RSSI = 0x34, MARCSTATE = 0x35;

struct RegValue {
    uint8_t reg;
    uint8_t value;
};

// 433.92 MHz, ASK/OOK, asynchronous serial mode (raw demodulated data on GDO0 and GDO2),
// 203 kHz receive filter, 5 kBaud data filter. 26 MHz crystal.
static const RegValue CONFIG[] = {
    {0x00, 0x0D}, // IOCFG2: serial data output
    {0x02, 0x0D}, // IOCFG0: serial data output
    {0x03, 0x47}, // FIFOTHR: ADC retention for filters below 325 kHz
    {0x07, 0x04}, // PKTCTRL1: no address check
    {0x08, 0x32}, // PKTCTRL0: asynchronous serial mode, infinite packet length, no CRC
    {0x0B, 0x06}, // FSCTRL1: IF 152 kHz
    {0x0D, 0x10}, // FREQ2
    {0x0E, 0xB0}, // FREQ1
    {0x0F, 0x71}, // FREQ0: 433.92 MHz
    {0x10, 0x87}, // MDMCFG4: filter bandwidth 203 kHz
    {0x11, 0x93}, // MDMCFG3: 5 kBaud
    {0x12, 0x30}, // MDMCFG2: ASK/OOK, no preamble/sync
    {0x13, 0x22}, // MDMCFG1
    {0x14, 0xF8}, // MDMCFG0
    {0x17, 0x30}, // MCSM1: stay in RX
    {0x18, 0x18}, // MCSM0: calibrate when going from IDLE to RX
    {0x19, 0x16}, // FOCCFG
    {0x1B, 0x07}, // AGCCTRL2: full gain range, 42 dB target
    {0x1C, 0x00}, // AGCCTRL1
    {0x1D, 0x91}, // AGCCTRL0: OOK decision boundary 8 dB
    {0x21, 0xB6}, // FREND1
    {0x22, 0x11}, // FREND0
    {0x23, 0xE9}, // FSCAL3
    {0x24, 0x2A}, // FSCAL2
    {0x25, 0x00}, // FSCAL1
    {0x26, 0x1F}, // FSCAL0
    {0x2C, 0x81}, // TEST2: OOK sensitivity settings for narrow filters
    {0x2D, 0x35}, // TEST1
    {0x2E, 0x09}, // TEST0
};

static uint8_t transfer(uint8_t header, uint8_t value, int bytes)
{
    spi_transaction_t t = {};
    t.length = 8 * bytes;
    t.flags = SPI_TRANS_USE_TXDATA | SPI_TRANS_USE_RXDATA;
    t.tx_data[0] = header;
    t.tx_data[1] = value;
    if (spi_device_polling_transmit(s_spi, &t) != ESP_OK) {
        return 0;
    }
    return t.rx_data[bytes - 1];
}

static void strobe(uint8_t command) { transfer(command, 0, 1); }
static void write_reg(uint8_t reg, uint8_t value) { transfer(reg, value, 2); }
static uint8_t read_reg(uint8_t reg) { return transfer(reg | 0x80, 0, 2); }
static uint8_t read_status(uint8_t reg) { return transfer(reg | 0xC0, 0, 2); }

bool init()
{
    spi_bus_config_t bus = {};
    bus.mosi_io_num = PIN_MOSI;
    bus.miso_io_num = PIN_MISO;
    bus.sclk_io_num = PIN_CLK;
    bus.quadwp_io_num = -1;
    bus.quadhd_io_num = -1;
    if (spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_DISABLED) != ESP_OK) {
        ESP_LOGE(TAG, "SPI bus init failed");
        return false;
    }
    spi_device_interface_config_t dev = {};
    dev.clock_speed_hz = 1000000;
    dev.mode = 0;
    dev.spics_io_num = PIN_CS;
    dev.queue_size = 1;
    if (spi_bus_add_device(SPI2_HOST, &dev, &s_spi) != ESP_OK) {
        ESP_LOGE(TAG, "SPI device init failed");
        return false;
    }

    strobe(SRES);
    vTaskDelay(pdMS_TO_TICKS(10));
    uint8_t part = read_status(PARTNUM);
    uint8_t version = read_status(VERSION);
    s_chip_id = (uint16_t)(part << 8) | version;
    if (version == 0x00 || version == 0xFF) {
        ESP_LOGE(TAG, "No CC1101 found (chip id 0x%04X)", s_chip_id);
        return false;
    }

    for (const RegValue &r : CONFIG) {
        write_reg(r.reg, r.value);
    }
    for (const RegValue &r : CONFIG) {
        if (read_reg(r.reg) != r.value) {
            ESP_LOGE(TAG, "Register 0x%02X did not keep its value", r.reg);
            return false;
        }
    }

    strobe(SIDLE);
    strobe(SRX);
    for (int i = 0; i < 50; i++) {
        vTaskDelay(pdMS_TO_TICKS(2));
        if ((read_status(MARCSTATE) & 0x1F) == 0x0D) { // RX
            s_ok = true;
            ESP_LOGI(TAG, "CC1101 ready, chip id 0x%04X, receiving on 433.92 MHz", s_chip_id);
            return true;
        }
    }
    ESP_LOGE(TAG, "CC1101 did not enter receive mode");
    return false;
}

bool ok() { return s_ok; }

uint16_t chip_id() { return s_chip_id; }

int rssi_dbm()
{
    if (!s_ok) {
        return -128;
    }
    int raw = (int8_t)read_status(RSSI);
    return raw / 2 - 74;
}

} // namespace cc1101

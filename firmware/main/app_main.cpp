// RF433 Matter gateway.
//
// A Matter bridge over Wi-Fi. Each learned 433 MHz remote button appears to controllers as a
// wireless button under the bridge. Switches are added, renamed and removed on the admin web
// page (http://<device ip>/). Wi-Fi credentials come only from standard Matter commissioning.

#include <esp_event.h>
#include <esp_log.h>
#include <esp_netif.h>
#include <esp_system.h>
#include <esp_wifi.h>
#include <nvs_flash.h>
#include <driver/gpio.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include <esp_matter.h>
#include <app/server/Server.h>
#include <setup_payload/OnboardingCodesUtil.h>

#include "cc1101.h"
#include "gateway.h"
#include "rf_rx.h"
#include "web.h"

using namespace esp_matter;

static const char *TAG = "app";

static const gpio_num_t BOOT_BUTTON = GPIO_NUM_9;
static const uint32_t RESET_HOLD_MS = 10000;
// These boards only keep a stable Wi-Fi link at reduced transmit power. Unit: 0.25 dBm (34 = 8.5 dBm).
static const int8_t WIFI_MAX_TX_POWER = 34;

static esp_err_t attribute_cb(attribute::callback_type_t, uint16_t, uint32_t, uint32_t, esp_matter_attr_val_t *, void *)
{
    return ESP_OK;
}

static esp_err_t identify_cb(identification::callback_type_t, uint16_t, uint8_t, uint8_t, void *)
{
    return ESP_OK;
}

static void matter_event_cb(const ChipDeviceEvent *event, intptr_t)
{
    switch (event->Type) {
    case chip::DeviceLayer::DeviceEventType::kCommissioningComplete:
        ESP_LOGI(TAG, "Matter: commissioning complete");
        break;
    case chip::DeviceLayer::DeviceEventType::kFailSafeTimerExpired:
        ESP_LOGW(TAG, "Matter: commissioning failed (fail-safe timer expired)");
        break;
    case chip::DeviceLayer::DeviceEventType::kFabricRemoved:
        ESP_LOGI(TAG, "Matter: a controller removed this device");
        break;
    default:
        break;
    }
}

static void wifi_event_handler(void *, esp_event_base_t, int32_t event_id, void *)
{
    if (event_id == WIFI_EVENT_STA_START || event_id == WIFI_EVENT_STA_CONNECTED) {
        esp_wifi_set_max_tx_power(WIFI_MAX_TX_POWER);
    }
}

static void ip_event_handler(void *, esp_event_base_t, int32_t event_id, void *data)
{
    if (event_id == IP_EVENT_STA_GOT_IP) {
        auto *event = static_cast<ip_event_got_ip_t *>(data);
        ESP_LOGI(TAG, "Admin page: http://" IPSTR "/", IP2STR(&event->ip_info.ip));
    }
}

static void rf_task(void *)
{
    gateway::run();
}

// Holding the BOOT button for 10 seconds erases everything (pairings, Wi-Fi, switches, password).
static void housekeeping_task(void *)
{
    gpio_config_t io = {};
    io.pin_bit_mask = 1ULL << BOOT_BUTTON;
    io.mode = GPIO_MODE_INPUT;
    io.pull_up_en = GPIO_PULLUP_ENABLE;
    gpio_config(&io);

    uint32_t held_ms = 0;
    uint32_t since_status_ms = 0;
    while (true) {
        vTaskDelay(pdMS_TO_TICKS(50));
        if (gpio_get_level(BOOT_BUTTON) == 0) {
            held_ms += 50;
            if (held_ms == RESET_HOLD_MS) {
                ESP_LOGW(TAG, "BOOT held for 10 s: factory reset");
                esp_matter::factory_reset();
            }
        } else {
            held_ms = 0;
        }

        since_status_ms += 50;
        if (since_status_ms >= 60000) {
            since_status_ms = 0;
            uint8_t controllers;
            {
                lock::ScopedChipStackLock stack_lock(portMAX_DELAY);
                controllers = chip::Server::GetInstance().GetFabricTable().FabricCount();
            }
            ESP_LOGI(TAG, "Status: %u controllers, free heap %u (lowest %u), radio %s, %u edges", controllers,
                     (unsigned)esp_get_free_heap_size(), (unsigned)esp_get_minimum_free_heap_size(),
                     cc1101::ok() ? "ok" : "MISSING", (unsigned)rf_rx::edge_count());
        }
    }
}

extern "C" void app_main()
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }

    node::config_t node_config;
    node_t *node = node::create(&node_config, attribute_cb, identify_cb);
    if (!node || !gateway::init(node)) {
        ESP_LOGE(TAG, "Could not create the Matter bridge");
        return;
    }

    err = esp_matter::start(matter_event_cb);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Matter start failed: %s", esp_err_to_name(err));
        return;
    }
    gateway::set_started();

    esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_event_handler, nullptr);
    esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, ip_event_handler, nullptr);
    esp_wifi_set_max_tx_power(WIFI_MAX_TX_POWER);
    if (esp_netif_t *sta = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF")) {
        esp_netif_set_hostname(sta, "rf433-gateway");
    }

    {
        lock::ScopedChipStackLock stack_lock(portMAX_DELAY);
        PrintOnboardingCodes(chip::RendezvousInformationFlags(chip::RendezvousInformationFlag::kBLE));
    }

    // The radio is optional for everything except receiving: the bridge and the admin page
    // still work without it, and the page reports that the receiver is missing.
    if (cc1101::init()) {
        rf_rx::start();
    }
    xTaskCreate(rf_task, "rf", 6144, nullptr, 6, nullptr);
    xTaskCreate(housekeeping_task, "housekeeping", 4096, nullptr, 3, nullptr);
    web::start();
}

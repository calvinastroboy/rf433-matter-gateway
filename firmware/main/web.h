// Admin web page on port 80: add, rename, test and remove switches, see pairing info, update firmware.
#pragma once

namespace web {

// Starts the HTTP server. Safe to call once networking is up.
void start();

} // namespace web

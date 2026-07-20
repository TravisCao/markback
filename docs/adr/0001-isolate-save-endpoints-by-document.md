# Isolate save endpoints by review document

Each review document uses an independent local save endpoint. The endpoint binds atomically to the first available port in the configurable default range `8737–8836`, and accepts a write only when the request carries that document’s generated identity. It exits after 24 hours without an accepted save so abandoned endpoints do not exhaust the range. This avoids coordination between concurrent AI conversations while preventing an occupied or reused port from producing a false successful save for the wrong document.

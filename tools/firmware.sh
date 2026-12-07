#!/bin/zsh
set -eu
cd "$(dirname "$0")/.."
cli="${ARDUINO_CLI:-arduino-cli}"
board='esp32:esp32:esp32s3:FlashSize=16M,PSRAM=opi,USBMode=hwcdc,CDCOnBoot=cdc'
case "${1:-build}" in
  build) "$cli" compile --fqbn "$board" --output-dir firmware/build firmware/MonsterDisplay ;;
  upload) "$cli" upload --fqbn "$board" --input-dir firmware/build --port "${2:-/dev/cu.usbmodem2101}" firmware/MonsterDisplay ;;
  *) echo 'Usage: tools/firmware.sh build | upload [serial-port]'; exit 2 ;;
esac

# Ember Mug 2 Resurrection

My 14 oz Sandstone Mug 2 sat uncharged for over a year. It wouldn't respond to any button presses or do anything other than cycle between yellow green and red. Leaving it on the coaster... it just flashed yellow → green → red. Swapping coasters did nothing. Replacing the battery got it to actually start up and pair, but it wouldn't charge on the coaster past 6%, and would keep the yellow/green/red cycle going.

I opened it up with wrench straps and removed the main board. I clamped onto the U7 flash chip and dumped the flash. It contained a fresh untouched mug firmware image and 6 telemetry records. Three battery records shared a charge history value of **238**. With Codex, I ran the Ember application from U7 in an emulator. Setting that one field to 238 made firmware 406 flash the same colors and skip its usual voltage and current requests.

Codex went buckwild and figured out how to flash the recovered stock firmware along with the board's oem (Nordic) mbr and bluetooth stack. This did require running leads to the board's pads and using a J-link

But everything works now! 
> [!WARNING]
> Erasing the controller wiped the factory bootloader and settings. I haven’t verified charging current, cell balance, charge termination or thermal protection.

## notes

[Firmware notes](FIRMWARE.md) . [Board and recovery](RECOVERY.md) · [Charger tests](EMULATION.md) · [Charge history](HISTORY.md) · [Test data](data/README.md) · [Replay scripts](replay/README.md)

# Ember Mug 2 Resurrection

My 14 oz Sandstone Mug 2 wouldn’t charge past 6%, even with a new battery. **After I reflashed the controller, the app showed 100% and the mug heated coffee again.**

It had sat uncharged for over a year. On the coaster it just flashed yellow → green → red. Swapping coasters did nothing. Replacing the battery got it to pair, but the lights came back at 6%.

I soldered leads to the board and read the external flash chip (U7). Three battery records shared a charge history value of **238**. With Codex, I ran the Ember application from U7 in an emulator. Setting that one field to 238 made firmware 406 flash the same colors and skip its usual voltage and current requests.

I kept the original Ember application, replaced the Nordic software and cleared the charge history. Since I changed both at once, I can’t tell which fixed charging. I also restored the Sandstone model setting.

I still have to re-pair the mug sometimes, and holding the button won’t trigger a factory reset.

> [!WARNING]
> Erasing the controller wiped the factory bootloader and settings. I haven’t verified charging current, cell balance, charge termination or thermal protection.

## Bench notes

[Board and recovery](RECOVERY.md) · [Charger tests](EMULATION.md) · [Charge history](HISTORY.md) · [Test data](data/README.md) · [Replay scripts](replay/README.md)

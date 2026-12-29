# Ember Mug 2 Resurrection

## overcoming the 6% charge ceiling and yellow -> green -> red led cycling

### this is an overview, for a more detailed summary, see [this summary](SUMMARY.md) 

I came across an Ember Mug 2 that sat uncharged for over a year. It wouldn't respond to any button presses or do anything other than cycle between yellow green and red. Leaving it on the coaster for hours did nothing. it just flashed yellow → green → red. Swapping to a known good coaster did nothing. Replacing the battery got it to actually start up and pair, but it STILL wouldn't charge on the coaster past 6%, and would keep the yellow/green/red cycle going.

I opened it up with wrench straps and removed the main board. I clamped onto the U7 flash chip and let codex take over.

codex connected to and dumped the u7 flash and began analyzing the dump. It contained a fresh untouched mug firmware image and 6 telemetry records. it began focusing on the battery charge history records and started testing observations by running a virtualized/emulated ember mug by using the found firmware in u7

playing with charge history values in the emulator, codex was able to replicate the yellow/green/red led condiditon by setting the history field to 238. this also made the mug skip its usual voltage and current requests.

Codex requested a bunch of close up pictures of the PCB and after identiying it, went buckwild and came up with a plan to erase everything and circumvent needing ember's bootloader, which we did NOT have.

It figured out how to flash the recovered stock firmware along with the board's oem (Nordic) mbr and bluetooth stack, and clear out the 238 value in memory.

This did require running (and soldering directly) leads to the board's pads and using a J-link SEGGER device

But everything works now! 



## notes

[Firmware notes](FIRMWARE.md) . [Board and recovery](RECOVERY.md) · [Charger tests](EMULATION.md) · [Charge history](HISTORY.md) · [Test data](data/README.md) · [Replay scripts](replay/README.md)

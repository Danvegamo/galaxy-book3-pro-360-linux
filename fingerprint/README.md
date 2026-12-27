# Fingerprint reader

The installer doesn't do this part. You have to build the library yourself.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

The reader (`1c7a:05a1`) needs SDCP support that my distro's libfprint doesn't have. I built [libfprint-egismoc-sdcp](https://github.com/itAlex240/libfprint-egismoc-sdcp) at commit `3042c86`, put the library in `/opt/libfprint-sdcp/lib`, and pointed only fprintd to it:

```bash
sudo install -Dm644 fingerprint/sdcp.conf /etc/systemd/system/fprintd.service.d/sdcp.conf
sudo systemctl daemon-reload
sudo systemctl restart fprintd
fingerprint/enroll.sh
```

`enroll.sh` enrolls your right index finger, asks you to touch the reader again, and checks that the reader kept it. For another finger: `fingerprint/enroll.sh left-index-finger`.

I don't include the compiled library here. It's third-party code that handles your login and your distro won't update it, so review it and build it yourself. To undo it, delete `sdcp.conf` and run the second and third commands again.

## It stopped recognizing my finger

The finger is saved inside the reader, not only on the disk. If the reader loses it, Linux deletes its own copy too, and from then on the lock screen and `sudo` only ask for the password. Check it from a terminal on the laptop:

```bash
fprintd-list "$USER"
journalctl -u fprintd | grep -i storage
```

If the list is empty and the log says `Print was not found on the devices storage`, enroll again with `fingerprint/enroll.sh`.

- **You still have Windows on the laptop:** this happened to me right after using Windows, with the SDCP library already installed. I think Windows Hello cleared the reader, but I haven't repeated it to be sure. I enrolled again with `enroll.sh` on 27 December 2026, and the finger unlocks the KDE lock screen.
- **It happens right after every enroll:** fprintd is using a library without SDCP. `systemctl show fprintd -p Environment` must show `/opt/libfprint-sdcp/lib`.

## Another way to install it

There's a second way now: [`fingerprint-fix`](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes/tree/main/fingerprint-fix) in Andycodeman's repo has an installer, and its list has this same laptop as confirmed on Arch. I haven't tried that installer.

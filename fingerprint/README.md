# Fingerprint reader

The installer doesn't do this part. You have to build the library yourself.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

The reader (`1c7a:05a1`) needs SDCP support that my distro's libfprint doesn't have. I built [libfprint-egismoc-sdcp](https://github.com/itAlex240/libfprint-egismoc-sdcp) at commit `3042c86`, put the library in `/opt/libfprint-sdcp/lib`, and pointed only fprintd to it:

```bash
sudo install -Dm644 fingerprint/sdcp.conf /etc/systemd/system/fprintd.service.d/sdcp.conf
sudo systemctl daemon-reload
sudo systemctl restart fprintd
fprintd-enroll
```

I don't include the compiled library here. It's third-party code that handles your login and your distro won't update it, so review it and build it yourself. To undo it, delete `sdcp.conf` and run the second and third commands again.

There's a second way now: [`fingerprint-fix`](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes/tree/main/fingerprint-fix) in Andycodeman's repo has an installer, and its list has this same laptop as confirmed on Arch. I haven't tried that installer.

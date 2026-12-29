# Camera

The short way is `./install.sh camera`. Below is the same thing by hand, step by step.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

The kernel driver only accepts a 19.2 MHz clock, and this laptop gives the sensor 26 MHz. You have this problem if you see:

```
ov02c10 i2c-OVTI02C1:00: error -EINVAL: external clock 26000000 is not supported
```

The 26 MHz fix comes from [samsung-galaxy-book-linux-fixes](https://github.com/Andycodeman/samsung-galaxy-book-linux-fixes). I added two things: a `rotation` option, because the sensor is mounted upside down here, and support for kernel 7.4. You can see only my changes in [`changes-from-upstream-fix.patch`](changes-from-upstream-fix.patch).

You need `dkms`, your kernel headers, `libcamera`, `libcamera-tools` and `pipewire-libcamera`. If Secure Boot is on, you also have to sign the module.

```bash
sudo cp -r camera/ov02c10-1.0 /usr/src/
sudo dkms install ov02c10/1.0
sudo install -Dm644 camera/ov02c10.conf /etc/modprobe.d/ov02c10.conf
sudo install -Dm644 camera/ov02c10.yaml /etc/libcamera/ipa/simple/ov02c10.yaml
install -Dm644 camera/50-camera-names.conf ~/.config/wireplumber/wireplumber.conf.d/50-camera-names.conf
sudo modprobe -r ov02c10; sudo modprobe ov02c10
systemctl --user restart wireplumber
cam -l
```

`cam -l` should list one internal front camera. In Brave or Chrome, turn on `chrome://flags/#enable-webrtc-pipewire-camera` if the camera doesn't show up.

I use this module on kernel 7.4.0-6 and the picture comes up the right way. After each kernel update, run `dkms status`. Kernel 7.4 broke this module once, and pacman only showed a warning.

The picture is grainy indoors. The optional [clean camera](clean-camera/README.md) removes most of the grain and gives 720p at 30 fps.

To undo it: `sudo dkms remove ov02c10/1.0 --all`, delete the files you copied, and restart.

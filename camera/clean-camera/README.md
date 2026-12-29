# Clean camera (optional)

The driver gives a working picture, but this small sensor is grainy indoors. This program adds a second camera called "Clean camera". It takes the real one at 1080p, removes the grain and gives 720p at 30 fps to any app that uses PipeWire.

[Back to the camera page](../README.md)

## Install

Install the [camera driver](../README.md) first. You also need `gcc`, `make`, `pkgconf`, the PipeWire headers and a CPU with AVX2.

```bash
cd camera/clean-camera
make install
```

Then choose "Clean camera" in your video call. It runs as your user, without `sudo`, and the real camera turns on only while an app uses it.

To change the strength or the sharpness, edit the two numbers in `clean-camera.service` (0 to 1) and run `make install` and `systemctl --user restart clean-camera`.

To undo it, run `systemctl --user disable --now clean-camera` and delete `~/.local/bin/clean-camera` and `~/.config/systemd/user/clean-camera.service`.

## How it works

1. It scales 1080p down to 720p by averaging, so no pixel is thrown away.
2. Where nothing moves, it averages each pixel over time.
3. Where something moves, it smooths but keeps the edges.
4. It adds sharpness only to detail that is stronger than the noise.

If the real camera stops sending frames, it opens it again. The app doesn't have to do anything.

## What I measured

On an i7-1360P with kernel 7.4.0-6 and libcamera 0.7.2, on 29 December 2026:

| Test | Result |
|---|---|
| Frame rate an app receives | 30.1 fps |
| Longest gap between frames | 40 to 43 ms |
| CPU | about half of one core |
| Recovery after I cut the link to the real camera | 6 to 7 seconds |

## Known limits

- The name of the real camera is fixed in the code (`REAL` in `clean-camera.c`). If `pw-cli ls Node | grep libcamera_input` shows another name, change it and build again.
- With a bright window behind you, your face still looks dark and slightly green.
- When Brave has just started, the first request for the camera can fail with `NotFoundError`. Trying again works.
- I haven't tested it in a real Google Meet call, or when the laptop sleeps during a call.

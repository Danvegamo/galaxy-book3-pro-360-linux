# Accents with the space bar

The short way is `./install.sh accents`. Below is the same thing by hand, step by step.

All the commands run from the main folder of the repo. [Back to the main page](../README.md).

I write in Spanish and English on a US keyboard, and I missed Quick Accent from PowerToys. Hold a letter and tap Space: `a` becomes `á`, then `à`, then `ä`. It also does `ñ`, `¿` and `¡`.

It needs `python-evdev` and the keyboard layout *English (US, intl., with AltGr dead keys)*. This program grabs your keyboards and has to see every key to work. It doesn't save anything and has no network access, but read the code before you install it.

```bash
sudo install -Dm644 quick-accent/quick-accent.py /usr/local/lib/quick-accent.py
sudo install -m644 quick-accent/quick-accent.service /etc/systemd/system/
sudo systemctl enable --now quick-accent
```

There's an optional mode where left Alt works like Command on a Mac for copy and paste. It's off by default, and you can turn it on in the service file.

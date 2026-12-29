CFLAGS = -O3 -march=native -ffast-math -Wall -fopenmp
OUT = clean-camera

$(OUT): clean-camera.c clean.h
	$(CC) $(CFLAGS) clean-camera.c -o $@ $$(pkg-config --cflags --libs libpipewire-0.3) -lm

install: $(OUT)
	install -Dm755 $(OUT) $(HOME)/.local/bin/clean-camera
	install -Dm644 clean-camera.service $(HOME)/.config/systemd/user/clean-camera.service
	systemctl --user daemon-reload
	systemctl --user enable --now clean-camera

.PHONY: install

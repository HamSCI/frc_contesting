# psk-dt-watchdog

A stopgap for W3USR-06: psk-recorder's FT8 slot timing drifts by seconds a
day, and when the decoders' DT passes about ±2.5 s, FT8 stops decoding and
vanishes from the map. On 17 Nov 2026 the DT went from +2.7 s to −2.3 s in six
hours. A restart re-anchors it: DT was +0.07 s and there were 221 FT8 spots in
the first minute after a restart at 04:00 UTC on 18 Nov.

Every 5 minutes, this timer checks psk-recorder's recent FT8 spots in
sigmond's sink, read-only. It restarts the recorder when the median DT
passes ±1.2 s, or when there have been no FT8 spots for 15 minutes. It never
restarts within 20 minutes of a start or more than once an hour. Every
decision is logged:

    journalctl -u psk-dt-watchdog.service

Install (root):

    install -m 755 psk-dt-watchdog /usr/local/sbin/psk-dt-watchdog
    install -m 644 psk-dt-watchdog.service psk-dt-watchdog.timer /etc/systemd/system/
    systemctl daemon-reload && systemctl enable --now psk-dt-watchdog.timer

Try it without restarting anything: `DRY_RUN=1 /usr/local/sbin/psk-dt-watchdog`.
Remove it: `systemctl disable --now psk-dt-watchdog.timer`.

The real fix belongs in psk-recorder's slot clock: report the drift to its
maintainers, with the `ANCHOR PAIR AUDIT` disagreements and the RTP gaps in
its log.

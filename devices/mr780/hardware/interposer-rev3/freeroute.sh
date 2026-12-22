#!/bin/sh
# Runs Freerouting 1.9.0 on interposer.dsn and writes interposer.ses. Then: route.py --import.
# Java 17+. Settings that routed the board of 2026-12-22 with nothing left unconnected: 300 passes, one optimizer
# thread. Lines 4, 5 and 17 are drawn and locked by gen_pcb.py; the router leaves them as they are.
# The jar lives in device-link/tools/freerouting/ (gitignored). Freerouting's own log goes to logs/ here.
cd "$(dirname "$0")"
JAR="$(cd ../../../../tools/freerouting && pwd)/freerouting-1.9.0.jar"
/opt/homebrew/opt/openjdk@21/bin/java -jar "$JAR" -de interposer.dsn -do interposer.ses -mp 300 -mt 1 2>&1 | tail -15
ls -la interposer.ses

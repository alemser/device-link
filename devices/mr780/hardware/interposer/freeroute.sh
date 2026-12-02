#!/bin/sh
# Runs Freerouting 1.9.0 on interposer.dsn and writes interposer.ses. Then: route.py --import.
# Same recipe as the HAT (groove-system/hardware): Java 17+, a desktop session (it opens its window even in batch
# mode), -mt 0 (its optimizer hung there). The jar lives in device-link/tools/freerouting/ (gitignored).
cd "$(dirname "$0")"
JAR="$(cd ../../../../tools/freerouting && pwd)/freerouting-1.9.0.jar"
/opt/homebrew/opt/openjdk@21/bin/java -jar "$JAR" -de interposer.dsn -do interposer.ses -mp 100 -mt 0 2>&1 | tail -15
ls -la interposer.ses

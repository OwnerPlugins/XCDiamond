#!/bin/bash

# One-line installer for XC Diamond (downloads the repo tarball from GitHub).
# NOTE: it needs the GitHub repo to be PUBLIC. For a private repo use the .ipk feed instead.

OWNER='OwnerPlugins'
REPO='XCDiamond'
BRANCH='main'
version='1.2'
changelog = 'First release: Stalker/MAG portal support, Live TV, Movies, Series with seasons and episodes, Catch-up and EPG. Xtream and Portal account support with automatic protocol detection. Category filtering, optimized loading speeds, and web interface with account status and secure access. Added licence self-service recovery and unregistration. Fixed playback, EPG, logo display, and portal stability issues.'


TMPPATH=/tmp/XCDiamond-install
FILEPATH=/tmp/XCDiamond-main.tar.gz
EXTRACT="$REPO-$BRANCH"

echo "Starting XCDiamond installation..."

if [ ! -d /usr/lib64 ]; then
    PLUGINPATH=/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond
else
    PLUGINPATH=/usr/lib64/enigma2/python/Plugins/Extensions/XCDiamond
fi

cleanup() {
    echo "Cleaning up temporary files..."
    [ -d "$TMPPATH" ] && rm -rf "$TMPPATH"
    [ -f "$FILEPATH" ] && rm -f "$FILEPATH"
}

detect_os() {
    if [ -f /var/lib/dpkg/status ]; then
        OSTYPE="DreamOs"
        STATUS="/var/lib/dpkg/status"
    elif [ -f /etc/opkg/opkg.conf ] || [ -f /var/lib/opkg/status ]; then
        OSTYPE="OE"
        STATUS="/var/lib/opkg/status"
    else
        OSTYPE="Unknown"
        STATUS=""
    fi
    echo "Detected OS type: $OSTYPE"
}

detect_os
cleanup
mkdir -p "$TMPPATH"

if ! command -v wget >/dev/null 2>&1; then
    echo "Installing wget..."
    case "$OSTYPE" in
        "DreamOs") apt-get update && apt-get install -y wget || { echo "Failed to install wget"; exit 1; } ;;
        "OE")      opkg update && opkg install wget || { echo "Failed to install wget"; exit 1; } ;;
        *)         echo "Unsupported OS type. Cannot install wget."; exit 1 ;;
    esac
fi

install_pkg() {
    local pkg=$1
    if [ -z "$STATUS" ] || ! grep -qs "Package: $pkg" "$STATUS" 2>/dev/null; then
        echo "Installing $pkg..."
        case "$OSTYPE" in
            "DreamOs") apt-get update && apt-get install -y "$pkg" || echo "Could not install $pkg, continuing..." ;;
            "OE")      opkg update && opkg install "$pkg" || echo "Could not install $pkg, continuing..." ;;
            *)         echo "Cannot install $pkg on unknown OS type, continuing..." ;;
        esac
    else
        echo "$pkg already installed"
    fi
}

# Optional extras: players for streaming and yt-dlp for the trailers. Failures are not fatal.
if [ "$OSTYPE" = "OE" ]; then
    echo "Installing optional multimedia packages..."
    for pkg in gstplayer exteplayer3 enigma2-plugin-systemplugins-serviceapp python3-yt-dlp; do
        install_pkg "$pkg"
    done
fi

echo "Downloading XCDiamond..."
wget --no-check-certificate "https://github.com/$OWNER/$REPO/archive/refs/heads/$BRANCH.tar.gz" -O "$FILEPATH"
if [ $? -ne 0 ]; then
    echo "Failed to download XCDiamond package! (is the repo public?)"
    cleanup; exit 1
fi

echo "Extracting package..."
tar -xzf "$FILEPATH" -C "$TMPPATH" || { echo "Failed to extract XCDiamond package!"; cleanup; exit 1; }

echo "Installing plugin files..."
mkdir -p "$PLUGINPATH"

SRC="$TMPPATH/$EXTRACT/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond"
SRC64="$TMPPATH/$EXTRACT/usr/lib64/enigma2/python/Plugins/Extensions/XCDiamond"
if [ -d "$SRC" ]; then
    cp -r "$SRC"/* "$PLUGINPATH/" 2>/dev/null
    echo "Copied from standard plugin directory"
elif [ -d "$SRC64" ]; then
    cp -r "$SRC64"/* "$PLUGINPATH/" 2>/dev/null
    echo "Copied from lib64 plugin directory"
elif [ -d "$TMPPATH/$EXTRACT/usr" ]; then
    cp -r "$TMPPATH/$EXTRACT/usr"/* /usr/ 2>/dev/null
    echo "Copied entire usr structure"
else
    echo "Could not find plugin files in extracted archive"
    find "$TMPPATH" -type d | head -n 10
    cleanup; exit 1
fi

sync
mkdir -p /etc/enigma2/xc 2>/dev/null

echo "Verifying installation..."
if [ -d "$PLUGINPATH" ] && [ -n "$(ls -A "$PLUGINPATH" 2>/dev/null)" ]; then
    echo "Plugin directory found and not empty: $PLUGINPATH"
else
    echo "Plugin installation failed or directory is empty!"
    cleanup; exit 1
fi

cleanup
sync

box_type=$(sed -n '1p' /etc/hostname 2>/dev/null || echo "Unknown")
distro_value="Unknown"; distro_version="Unknown"
if [ -r /etc/os-release ]; then
    distro_value=$(grep '^NAME=' /etc/os-release 2>/dev/null | cut -d'"' -f2)
    distro_version=$(grep '^VERSION_ID=' /etc/os-release 2>/dev/null | cut -d'"' -f2)
fi
python_vers=$( (python --version || python3 --version) 2>&1 | grep '^Python' | head -n 1)

cat <<INFO

#########################################################
#       XCDiamond $version INSTALLED SUCCESSFULLY        #
#                developed by LULULLA                   #
#            https://www.linuxsat-support.com           #
#########################################################
#        Restart the Enigma2 GUI to complete            #
#########################################################
Debug information:
BOX MODEL: $box_type
OS SYSTEM: $OSTYPE
PYTHON: $python_vers
IMAGE NAME: ${distro_value:-Unknown}
IMAGE VERSION: ${distro_version:-Unknown}
PLUGIN VERSION: $version
INFO

exit 0

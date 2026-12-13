#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .nwp-linux/bin/nwp ]; then
    exec sh install science
fi
exec .nwp-linux/bin/nwp start --open

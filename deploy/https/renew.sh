#!/bin/sh
# Check renewal four times a day in the Certbot container.
set -eu
mkdir -p /etc/crontabs
printf '%s\n' '17 */6 * * * /usr/local/bin/python /opt/https/certificates.py renew >> /proc/1/fd/1 2>> /proc/1/fd/2' > /etc/crontabs/root
exec crond -f -l 8

FROM python:3.14.6

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/trainercast/src

RUN apt-get update \
 && apt-get install -y --no-install-recommends usbutils \
 && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir pyserial pyusb dbus-next

COPY docker-entrypoint.sh /usr/local/bin/trainercast-docker-entrypoint
RUN chmod +x /usr/local/bin/trainercast-docker-entrypoint

ENTRYPOINT ["/usr/local/bin/trainercast-docker-entrypoint"]

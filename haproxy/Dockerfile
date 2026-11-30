FROM haproxy:3.2-alpine

USER root
RUN apk add --no-cache iproute2 su-exec
COPY common/net-init.sh /usr/local/bin/net-init.sh
RUN chmod 755 /usr/local/bin/net-init.sh
COPY haproxy/haproxy.cfg /usr/local/etc/haproxy/haproxy.cfg

ENTRYPOINT ["/usr/local/bin/net-init.sh"]
CMD ["su-exec", "haproxy", "haproxy", "-W", "-db", "-f", "/usr/local/etc/haproxy/haproxy.cfg"]

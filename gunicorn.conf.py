# file gunicorn.conf.py
# coding=utf-8
# Reference: https://github.com/benoitc/gunicorn/blob/master/examples/example_config.py

loglevel = 'info'
errorlog = "-"
accesslog = "-"

# {request_id}e: the entry of the WSGI environ set in app/__init__.py. The same
# id opens every line the app logs for that request.
access_log_format = (
    '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" '
    '[ReqID:%({request_id}e)s]'
)

# Only nginx, on the same machine, talks to gunicorn. On 0.0.0.0 every device
# in the network could reach the API without TLS.
bind = '127.0.0.1:5050'
workers = 3
# workers = multiprocessing.cpu_count() * 2

# Scoring a stage blocks a worker while it reads several pages of the
# results sites, up to a couple of minutes if they are slow. 3 minutes gives
# enough headroom without letting truly hung workers hold the slot forever.
timeout = 3 * 60  # 3 minutes

# HTTP keep-alive timeout. 5s is the gunicorn recommendation for
# servers behind a reverse proxy; the previous 24-hour value was a
# copy-paste typo and caused idle sockets to linger across deploys.
keepalive = 5

capture_output = True

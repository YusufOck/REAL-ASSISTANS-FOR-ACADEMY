from uvicorn_worker import UvicornWorker


class RealtimeWorker(UvicornWorker):
    CONFIG_KWARGS = {
        'loop': 'asyncio', 'http': 'h11', 'lifespan': 'off',
        'ws': 'websockets', 'ws_max_size': 8192, 'ws_max_queue': 16,
        'ws_ping_interval': 20, 'ws_ping_timeout': 20,
        'limit_concurrency': 64,
    }

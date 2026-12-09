"""PC algorithm server: the shared allocation core behind TCP (D13). See specs/004-algo-server."""
from algo_server.server import TcpAlgorithmServer, make_allocator

__all__ = ["TcpAlgorithmServer", "make_allocator"]

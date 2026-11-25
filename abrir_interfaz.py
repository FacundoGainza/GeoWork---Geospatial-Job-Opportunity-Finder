from functools import partial
from http.server import SimpleHTTPRequestHandler
from socketserver import TCPServer
from pathlib import Path
import webbrowser

ROOT = Path(__file__).resolve().parent
PORT_RANGE = range(8765, 8776)


def create_server(port):
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    return TCPServer(("127.0.0.1", port), handler)


def main():
    for port in PORT_RANGE:
        try:
            server = create_server(port)
            break
        except OSError:
            continue
    else:
        raise RuntimeError("No se encontró un puerto libre entre 8765 y 8775")
    url = f"http://127.0.0.1:{port}/output/interfaz.html"
    webbrowser.open(url)
    print(f"Interfaz visual: {url}")
    print("Presioná Ctrl+C para cerrar el servidor local.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

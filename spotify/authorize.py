#!/usr/bin/env python3
"""Authorize a Spotify account with PKCE and obtain a refresh token."""
import base64
import hashlib
import http.server
import secrets
import urllib.parse
import webbrowser
import requests

REDIRECT_URI = "http://127.0.0.1:5173"
TOKEN_URL = "https://accounts.spotify.com/api/token"
AUTHORIZE_URL = "https://accounts.spotify.com/authorize"

def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def main():
    client_id = input("Spotify Client ID: ").strip()
    if not client_id:
        raise SystemExit("Falta el Client ID.")
    verifier = b64url(secrets.token_bytes(32))
    challenge = b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = secrets.token_urlsafe(24)
    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": state,
    }
    auth_url = AUTHORIZE_URL + "?" + urllib.parse.urlencode(params)

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        auth_code = None
        error = None
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if query.get("state", [""])[0] != state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"State validation failed. Close this tab.")
                return
            CallbackHandler.auth_code = query.get("code", [None])[0]
            CallbackHandler.error = query.get("error", [None])[0]
            self.send_response(200 if CallbackHandler.auth_code else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            message = ("Spotify authorization received. You can close this tab."
                       if CallbackHandler.auth_code else "Spotify authorization failed. You can close this tab.")
            self.wfile.write(("<html><body><h2>" + message + "</h2></body></html>").encode("utf-8"))
        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 5173), CallbackHandler)
    server.timeout = 300
    print("\nAbriendo Spotify para autorizar la aplicación...")
    webbrowser.open(auth_url)
    server.handle_request()
    server.server_close()
    if not CallbackHandler.auth_code:
        raise SystemExit("No se recibió autorización: " + str(CallbackHandler.error or "tiempo agotado"))

    response = requests.post(TOKEN_URL, data={
        "grant_type": "authorization_code",
        "code": CallbackHandler.auth_code,
        "redirect_uri": REDIRECT_URI,
        "client_id": client_id,
        "code_verifier": verifier,
    }, timeout=30)
    if not response.ok:
        raise SystemExit("Spotify rechazó el intercambio del código: " + response.text)
    refresh_token = response.json().get("refresh_token")
    if not refresh_token:
        raise SystemExit("Spotify no devolvió un refresh_token.")
    print("\nAUTORIZACIÓN COMPLETADA.")
    print("Copia este valor en el secreto de GitHub SPOTIFY_REFRESH_TOKEN:")
    print("\n" + refresh_token + "\n")
    print("Trátalo como una contraseña: no lo compartas ni lo publiques.")

if __name__ == "__main__":
    main()

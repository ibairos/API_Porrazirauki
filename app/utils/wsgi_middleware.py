from flask import g
import uuid

class RequestIDMiddleware:
    def __init__(self, wsgi_app, app):
        self.wsgi_app = wsgi_app
        self.app = app # Store the Flask application instance

    def __call__(self, environ, start_response):
        with self.app.app_context(): # This is the correct way to use app_context
            g.request_id = environ.get('HTTP_X_REQUEST_ID') or str(uuid.uuid4())
        
        return self.wsgi_app(environ, start_response)
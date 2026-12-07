import os
import sys
print("Server script started")
sys.stdout.flush()
from waitress import serve
print("Waitress imported")
from ecommerce.wsgi import application
print("WSGI application imported")
if __name__ == '__main__':
    print("Starting server on port 8001")
    serve(application, host='0.0.0.0', port=8001, threads=8)
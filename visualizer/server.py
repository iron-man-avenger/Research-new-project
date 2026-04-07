import http.server
import socketserver
import json
import subprocess
import os
import sys

# Set encoding for output to handle special characters on Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.detach())
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.detach())

PORT = 8000
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class MyHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Initialize the parent class with the current directory as base
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        # Ensure we serve files from the visualizer directory correctly
        path = http.server.SimpleHTTPRequestHandler.translate_path(self, path)
        relpath = os.path.relpath(path, os.getcwd())
        fullpath = os.path.join(DIRECTORY, relpath)
        return fullpath

    def do_GET(self):
        if self.path == '/api/graph':
            try:
                root_dir = os.path.abspath(os.path.join(DIRECTORY, ".."))
                graph_path = os.path.join(root_dir, "output", "graph.graphml")
                with open(graph_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-type', 'application/xml')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(content.encode('utf-8'))
                return
            except Exception as e:
                self.send_error(404, f"Graph not found: {str(e)}")
                return
        
        super().do_GET()

    def do_POST(self):
        if self.path == '/api/query':
            try:
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                query = data.get('query', '')

                print(f"--- Received Query: {query} ---")
                
                # Run graphrag query
                # Root is parent of visualizer/ (GraphRAG)
                root_dir = os.path.abspath(os.path.join(DIRECTORY, ".."))
                # Venv is parent of GraphRAG
                venv_dir = os.path.abspath(os.path.join(root_dir, "..", ".venv"))
                graphrag_exe = os.path.join(venv_dir, "Scripts", "graphrag.exe")
                
                # Use shell=True for Windows and provide the full command string
                cmd = f'"{graphrag_exe}" query --root . --method local "{query}"'
                
                print(f"Executing: {cmd}")
                
                result = subprocess.run(
                    cmd, 
                    cwd=root_dir, 
                    capture_output=True, 
                    text=True,
                    shell=True,
                    encoding='utf-8',
                    errors='replace'
                )
                
                success = result.returncode == 0
                output = result.stdout if success else result.stderr
                
                # Check for empty output which sometimes happens if command fails silently
                if not output.strip() and not success:
                    output = "Command failed with no output."
                
                response = {
                    "success": success,
                    "output": output
                }
            except Exception as e:
                print(f"Error executing query: {e}")
                response = {"success": False, "output": str(e)}

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*') # Allow CORS for easy testing
            self.end_headers()
            self.wfile.write(json.dumps(response).encode('utf-8'))
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        # Handle CORS preflight
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

# Use Allow Reuse Address to avoid port lock conflicts during restarts
socketserver.TCPServer.allow_reuse_address = True

with socketserver.TCPServer(("", PORT), MyHandler) as httpd:
    print(f"GraphRAG Visualizer Server running at: http://localhost:{PORT}")
    print(f"Serving files from: {DIRECTORY}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        httpd.server_close()

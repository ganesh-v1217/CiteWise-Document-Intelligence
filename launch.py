"""Use an available local port. Start only this copy and leave older servers alone."""
import importlib.util
import socket
import subprocess
import sys
import time
from pathlib import Path
import webbrowser
from urllib.request import build_opener,ProxyHandler

ROOT=Path(__file__).resolve().parent

def port_number():
    for port in range(8521,8551):
        with socket.socket() as sock:
            try:
                sock.bind(('127.0.0.1',port))
                return port
            except OSError:
                pass
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]

def start(open_browser=True):
    missing=[package for package in ['streamlit','pypdf'] if importlib.util.find_spec(package) is None]
    if missing:
        print('Please select the Python (DocuMind) kernel or follow the README setup instructions.')
        return None,None
    port=port_number()
    url=f'http://127.0.0.1:{port}'
    cmd=[sys.executable,'-m','streamlit','run','app.py','--server.headless=true',
         '--server.address=127.0.0.1',f'--server.port={port}','--server.fileWatcherType=none',
         '--browser.gatherUsageStats=false']
    try:
        process=subprocess.Popen(cmd,cwd=ROOT)
    except OSError:
        print('Could not start Python. Open the extracted folder and use Python (DocuMind).')
        return None,None
    local=build_opener(ProxyHandler({}))
    for _ in range(160):
        if process.poll() is not None:
            print('The server closed. Check your Python environment and follow the README setup.')
            return None,None
        try:
            with local.open(url+'/_stcore/health',timeout=.5) as status:
                if status.status==200:
                    print('DocuMind is ready. Open',url)
                    if open_browser:
                        try:
                            webbrowser.open(url)
                        except Exception:
                            pass
                    return process,url
        except OSError:
            pass
        time.sleep(.25)
    print('Startup is slow. Wait a moment, then open',url)
    return process,url

if __name__=='__main__':
    server,_=start()
    if server is None:
        sys.exit(1)
    try:
        server.wait()
    except KeyboardInterrupt:
        server.terminate()

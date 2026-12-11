import websocket
import ssl

import json
from pprint import pprint
from time import sleep
import datetime as dt
import threading
from . import glob
from . import functions as fn


te_url = glob.STREAM_URL


reconnect_timeout = 60
function_to_restart = ["", ""]


# Set when the user presses Ctrl+C (or the program exits) while connected,
# so run() stops instead of reconnecting.
_stop_requested = threading.Event()


def on_error(ws, error):
    # websocket-client reports Ctrl+C here before it stops the connection.
    if isinstance(error, (KeyboardInterrupt, SystemExit)):
        _stop_requested.set()
        return
    print(error)


def on_open(ws):
    print("+++ Socket is open!")
    for ev in glob._event:
        print("+++ Subscribe to {0}".format(ev))
        ws.send(json.dumps({"topic": "subscribe", "to": ev}))


def build_url():
    return te_url + "?client=" + glob.apikey + "&app=python&token=20171116"


def start_socket(on_message_client, *args):
    """Open one connection and block until it closes. run() reconnects."""
    on_close_client = args[0] if args else function_to_restart[1]

    def _on_message(web_sock, message):
        """
        made so we do not have to reinitialize connection
        """
        t = threading.Thread(target=on_message_client, args=(web_sock, message))
        t.start()

    def _on_close(web_sock, *close_info):
        # websocket-client 1.x passes (ws, close_status_code, close_msg);
        # accept any form. Reconnecting is run()'s job, not this callback's.
        if on_close_client:
            t = threading.Thread(
                target=on_close_client,  # type: ignore
                args=(web_sock, json.dumps({"msg": "CLOSING"})),
            )
            t.start()

    # The URL carries the API key: only ever send it encrypted (wss://).
    fn.checkKeyDestination(te_url, "wss", "ws")
    ws = websocket.WebSocketApp(  # type: ignore
        build_url(), on_message=_on_message, on_error=on_error, on_close=_on_close
    )

    ws.on_open = on_open
    # Always verify the server certificate: the URL carries the API key.
    ws.run_forever(sslopt={"cert_reqs": ssl.CERT_REQUIRED, "check_hostname": True})
    ws.close()


def run(on_message_client, *args):  ##passing on args ('on_close_client')
    """
    Stream until stopped with Ctrl+C. When the connection drops, wait
    reconnect_timeout seconds and connect again (in a loop, not by recursion).
    """
    websocket.enableTrace(False)  # type: ignore
    function_to_restart[0] = on_message_client
    if args:
        function_to_restart[1] = args[0]
    _stop_requested.clear()

    while True:
        try:
            start_socket(function_to_restart[0], function_to_restart[1])
        except KeyboardInterrupt:
            return
        if _stop_requested.is_set():
            return
        print("### closed ### reconnect in " + str(reconnect_timeout) + " seconds")
        try:
            sleep(reconnect_timeout)
        except KeyboardInterrupt:
            return

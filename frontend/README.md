# VBert mobile preview

Open index.html in Safari. The German preview uses plain HTML, CSS and JavaScript with four illustrated examples. Add one to five photos per new item. Title and price are available only when editing. All changes and selected photos stay in the current page until reload. No upload, inference, marketplace access or persistent storage is connected.

To test on an iPhone on a trusted local network, run the following from the repository root, replacing LAN_IP with the Mac’s local Wi-Fi address.

    python3 -m http.server 8080 --bind LAN_IP --directory frontend

Open http://LAN_IP:8080 in Safari. Stop the server with Ctrl+C. This temporary static server exposes the frontend directory to the local network without authentication. Keep private files out of that directory.

from flask import Flask, request, jsonify
import requests
import config
import logging
from datetime import datetime

app = Flask(__name__)
logging.basicConfig(
    filename='trades.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

@app.route('/webhook', methods=['POST'])
def webhook():
    try:
        data = request.json

        # Security check
        if data.get('secret') != config.WEBHOOK_SECRET:
            logging.warning("Unauthorized webhook attempt")
            return jsonify({"status": "unauthorized"}), 401

        logging.info(f"Signal received: {data}")

        # Forward signal to local laptop script
        local_url = f"http://{config.LOCAL_IP}:6000/trade"
        response = requests.post(local_url, json=data, timeout=10)

        return jsonify({"status": "forwarded", "local_response": response.json()}), 200

    except Exception as e:
        logging.error(f"Error: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/', methods=['GET'])
def health():
    return jsonify({"status": "running", "time": str(datetime.now())}), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
from flask import Flask, request, jsonify
import requests
import os
import logging
from datetime import datetime

app = Flask(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

WEBHOOK_SECRET = os.environ.get('WEBHOOK_SECRET', 'mywebhooksecret123')
LOCAL_IP = os.environ.get('LOCAL_IP', '192.168.1.37')

@app.route('/webhook', methods=['POST'])
def webhook():
    try:
        data = request.json

        if data.get('secret') != WEBHOOK_SECRET:
            logging.warning("Unauthorized webhook attempt")
            return jsonify({"status": "unauthorized"}), 401

        logging.info(f"Signal received: {data}")

        local_url = f"http://{LOCAL_IP}:6000/trade"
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
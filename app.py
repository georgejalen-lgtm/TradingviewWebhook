from flask import Flask, request, jsonify
import MetaTrader5 as mt5
import config
import logging
from datetime import datetime

# ===== SETUP =====
app = Flask(__name__)
logging.basicConfig(
    filename='trades.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

# ===== CONNECT TO MT5 =====
def connect_mt5():
    if not mt5.initialize():
        logging.error("MT5 initialization failed")
        return False
    
    authorized = mt5.login(
        config.MT5_LOGIN,
        password=config.MT5_PASSWORD,
        server=config.MT5_SERVER
    )
    
    if not authorized:
        logging.error(f"MT5 login failed: {mt5.last_error()}")
        return False
    
    logging.info("MT5 connected successfully")
    return True

# ===== CLOSE ALL OPEN TRADES =====
def close_all_trades(symbol):
    positions = mt5.positions_get(symbol=symbol)
    if positions is None or len(positions) == 0:
        return True
    
    for position in positions:
        if position.magic != config.MAGIC_NUMBER:
            continue
            
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            continue

        if position.type == mt5.ORDER_TYPE_BUY:
            close_price = tick.bid
            close_type = mt5.ORDER_TYPE_SELL
        else:
            close_price = tick.ask
            close_type = mt5.ORDER_TYPE_BUY

        request_close = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": position.volume,
            "type": close_type,
            "position": position.ticket,
            "price": close_price,
            "deviation": 20,
            "magic": config.MAGIC_NUMBER,
            "comment": "Webhook close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request_close)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logging.error(f"Close failed: {result.retcode} - {result.comment}")
        else:
            logging.info(f"Closed trade: {position.ticket}")
    
    return True

# ===== OPEN NEW TRADE =====
def open_trade(symbol, action):
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        logging.error(f"Cannot get tick for {symbol}")
        return False

    if action == "buy":
        order_type = mt5.ORDER_TYPE_BUY
        price = tick.ask
    else:
        order_type = mt5.ORDER_TYPE_SELL
        price = tick.bid

    request_open = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": config.LOT_SIZE,
        "type": order_type,
        "price": price,
        "deviation": 20,
        "magic": config.MAGIC_NUMBER,
        "comment": "Webhook open",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request_open)
    if result.retcode != mt5.TRADE_RETCODE_DONE:
        logging.error(f"Open failed: {result.retcode} - {result.comment}")
        return False
    
    logging.info(f"Opened {action} trade on {symbol} at {price} lot size {config.LOT_SIZE}")
    return True

# ===== WEBHOOK ENDPOINT =====
@app.route('/webhook', methods=['POST'])
def webhook():
    try:
        data = request.json
        
        # Security check
        if data.get('secret') != config.WEBHOOK_SECRET:
            logging.warning("Unauthorized webhook attempt")
            return jsonify({"status": "unauthorized"}), 401
        
        # Get signal details
        ticker = data.get('ticker')
        action = data.get('action', '').lower()
        
        if not ticker or action not in ['buy', 'sell']:
            logging.warning(f"Invalid signal received: {data}")
            return jsonify({"status": "invalid signal"}), 400
        
        logging.info(f"Signal received: {action} on {ticker}")
        
        # Connect to MT5
        if not connect_mt5():
            return jsonify({"status": "MT5 connection failed"}), 500
        
        # Close any existing trades first (flip system)
        close_all_trades(ticker)
        
        # Open new trade in signal direction
        success = open_trade(ticker, action)
        
        # Disconnect MT5
        mt5.shutdown()
        
        if success:
            return jsonify({"status": "success", "action": action, "symbol": ticker}), 200
        else:
            return jsonify({"status": "trade failed"}), 500
            
    except Exception as e:
        logging.error(f"Webhook error: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500

# ===== HEALTH CHECK =====
@app.route('/', methods=['GET'])
def health():
    return jsonify({"status": "running", "time": str(datetime.now())}), 200

# ===== RUN SERVER =====
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
import yfinance as yf

# Use ".NS" for NSE (e.g., "RELIANCE.NS") or ".BO" for BSE
ticker = "RELIANCE.NS" 

# Download daily historical data
#df = yf.download(ticker, start="2026-11-20", end="2026-11-28", interval="1d")
df = yf.download(ticker, period="2y", interval="1d")

print(df.head())
df.to_csv(f"{ticker}_2y_daily.csv")
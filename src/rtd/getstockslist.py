import pandas as pd

# Public master CSV dump containing all NSE and BSE instruments
url = "https://api.kite.trade/instruments"

# Load directly into pandas
df = pd.read_csv(url)

df.to_csv("all_stocks.csv")
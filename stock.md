1. We need

Functon#1
	- Download daily this list and save to sql. https://kite.trade/docs/connect/v3/market-quotes/#instruments
	
Function#2
	- Intrerface to select List of Instruments to WATCH and gather data real time. 
	- Interaface to view selected instruments, Its DAY HIGH,LOW and X Moving average to be calculated on various chart time frame like 1, 5 , 15 minute
	- Moving average has to be calculated realtime from 9:15 AM to 3:30PM. For Various Timeline like 1 minute, 5 minute, 15 Minute, 1hour.
	- Example if Moving average if i set to 25, then 25 candles of 1 minute , 5 minutem 15 minutes has to be present on database at start of 9:15 to keep calcuting moving average. 
	- Keep requesting API with moving average of Every end of 1 minute , 5 minute, 15minutes, 1hour of respective candle and calculate moving average.
	- You can request from this API of candles https://kite.trade/docs/connect/v3/historical/
	- API to output Moving average of each instrument with last update date with day high and low.

	
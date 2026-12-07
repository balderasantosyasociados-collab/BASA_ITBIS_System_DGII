@echo off 
start http://localhost:8540 
streamlit run basa_produccion_100.py --server.port 8540 --server.maxUploadSize 2000 

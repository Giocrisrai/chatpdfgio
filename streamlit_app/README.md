# Streamlit client

Web client for the ChatPDFGio API: sign in, upload documents and ask questions.
It needs `API_URL` pointing at the API and `FIREBASE_API_KEY` for sign-in
(`AUTH_DISABLED=true` skips it, for local use only).
See the [main README](../README.md).

```bash
pip install -r requirements.txt
AUTH_DISABLED=true API_URL=http://localhost:8000 streamlit run main.py
```

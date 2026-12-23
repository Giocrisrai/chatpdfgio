"""Streamlit client: sign in, upload documents and ask questions about them."""

import logging
import os

import streamlit as st
from dotenv import load_dotenv

from app.api_client import CONTENT_TYPES, ask, plain_brackets, upload
from app.authentication import AuthUnavailable, auth_disabled, sign_in

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

API_URL = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
EXAMPLES = ("¿De qué trata el documento?", "¿Qué fechas o plazos menciona?")


def show_sign_in() -> None:
    st.subheader("Inicia sesión")
    with st.form("sign_in"):
        email = st.text_input("Correo", autocomplete="email")
        password = st.text_input("Contraseña", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Entrar", type="primary")
    if not submitted:
        return
    try:
        user = sign_in(email.strip(), password)
    except AuthUnavailable as error:
        logger.error("sign-in unavailable: %s", error)
        st.error("El inicio de sesión no está disponible. Avisa a quien administra la aplicación.")
        return
    if user is None:
        st.error("Correo o contraseña incorrectos.")
        return
    st.session_state.user = user
    st.rerun()


def show_documents() -> None:
    with st.sidebar:
        st.header("Documentos")
        with st.form("upload", clear_on_submit=True):
            files = st.file_uploader(
                "PDF, Word, PowerPoint, texto o audio",
                type=list(CONTENT_TYPES),
                accept_multiple_files=True,
            )
            submitted = st.form_submit_button("Procesar", type="primary")
        if submitted and not files:
            st.warning("Elige al menos un archivo.")
        elif submitted:
            with st.spinner("Procesando archivos…"):
                results = upload([(file.name, file.getvalue()) for file in files], API_URL)
            if results is None:
                st.error("No se pudo conectar con el servidor. Inténtalo de nuevo.")
            for result in results or []:
                name = plain_brackets(result["filename"])
                if result.get("status") == "Success":
                    if name not in st.session_state.documents:
                        st.session_state.documents.append(name)
                else:
                    st.error(f"{name}: {plain_brackets(result.get('message', 'error'))}")
        for name in st.session_state.documents:
            st.markdown(f"✅ {name}")


def show_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        st.markdown(plain_brackets(message["text"]))
        if message.get("sources"):
            places = (f"{item['source']} ({item['location']})" for item in message["sources"])
            st.caption("Fuentes: " + plain_brackets(" · ".join(places)))


def show_chat() -> None:
    for message in st.session_state.messages:
        show_message(message)
    question = st.chat_input("Pregunta sobre tus documentos", max_chars=2000)
    if not st.session_state.messages:
        if not st.session_state.documents:
            st.info("Sube un documento en el panel lateral y luego haz tu pregunta.")
        else:
            for column, example in zip(st.columns(len(EXAMPLES)), EXAMPLES):
                if column.button(example, use_container_width=True):
                    question = example
    if not question:
        return
    asked = {"role": "user", "text": question}
    show_message(asked)
    with st.spinner("Buscando en tus documentos…"):
        body = ask(question, API_URL)
    if body is None:
        st.error("No se pudo obtener la respuesta. Inténtalo de nuevo.")
        return
    answer = {"role": "assistant", "text": body["response"], "sources": body.get("sources", [])}
    st.session_state.messages += [asked, answer]
    st.rerun()


def main() -> None:
    st.set_page_config(page_title="ChatPDFGio", page_icon="📄")
    st.session_state.setdefault("user", "local" if auth_disabled() else None)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("documents", [])

    logo = os.environ.get("LOGO_URL")
    if logo:
        st.image(logo, width=240)
    st.title("ChatPDFGio")
    st.caption("Pregunta a tus documentos y recibe respuestas con el archivo y la página de origen.")

    if not st.session_state.user:
        show_sign_in()
        return
    show_documents()
    if not auth_disabled():
        with st.sidebar:
            st.divider()
            st.caption(f"Sesión: {st.session_state.user}")
            if st.button("Cerrar sesión"):
                st.session_state.clear()
                st.rerun()
    show_chat()


main()

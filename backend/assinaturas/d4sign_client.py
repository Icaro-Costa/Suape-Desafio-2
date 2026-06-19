"""
Cliente HTTP para D4Sign API v1.
Docs: https://docapi.d4sign.com.br/
"""
import httpx
from config import settings


class D4SignClient:
    def __init__(self):
        self.base = settings.d4sign_base_url
        self.token = settings.d4sign_token
        self.crypt_key = settings.d4sign_crypt_key

    def _headers(self) -> dict:
        return {"Accept": "application/json"}

    def _params(self) -> dict:
        return {"tokenAPI": self.token, "cryptKey": self.crypt_key}

    async def upload_documento(self, pdf_bytes: bytes, nome_arquivo: str, safe_id: str) -> dict:
        """Faz upload do PDF para o cofre D4Sign e retorna o uuid do documento."""
        url = f"{self.base}/documents/{safe_id}/upload"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                params=self._params(),
                files={"file": (nome_arquivo, pdf_bytes, "application/pdf")},
            )
        resp.raise_for_status()
        return resp.json()

    async def criar_documento_signatarios(
        self,
        doc_uuid: str,
        signatarios: list,
    ) -> dict:
        """
        Adiciona lista de signatários a um documento.
        signatarios: [{"email": str, "act": "1"}, ...]  act=1 = assinatura
        """
        url = f"{self.base}/documents/{doc_uuid}/createlist"
        payload = {"signatories": signatarios}
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, params=self._params(), data=payload)
        resp.raise_for_status()
        return resp.json()

    async def enviar_para_assinar(self, doc_uuid: str, mensagem: str = "") -> dict:
        """Dispara o envio do documento para assinatura (e-mails D4Sign)."""
        url = f"{self.base}/documents/{doc_uuid}/sendtosigner"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                url,
                params=self._params(),
                data={"message": mensagem, "workflow": "0"},
            )
        resp.raise_for_status()
        return resp.json()

    async def cancelar_documento(self, doc_uuid: str, motivo: str = "") -> dict:
        url = f"{self.base}/documents/{doc_uuid}/cancel"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                url,
                params=self._params(),
                data={"comment": motivo},
            )
        resp.raise_for_status()
        return resp.json()

    async def baixar_pdf_assinado(self, doc_uuid: str) -> bytes:
        url = f"{self.base}/documents/{doc_uuid}/download"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.get(url, params=self._params())
        resp.raise_for_status()
        return resp.content

    async def info_documento(self, doc_uuid: str) -> dict:
        url = f"{self.base}/documents/{doc_uuid}"
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=self._params())
        resp.raise_for_status()
        return resp.json()


d4sign = D4SignClient()

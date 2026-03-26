"""
╔══════════════════════════════════════════╗
║        BANCO PYTHON — FastAPI            ║
║        API REST Completa                 ║
╚══════════════════════════════════════════╝

Rodar:
    pip install fastapi uvicorn python-jose[cryptography] passlib[bcrypt]
    uvicorn main:app --reload

Docs interativas:
    http://localhost:8000/docs
"""

import os
import json
import hashlib
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_DOWN
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator, model_validator
from jose import JWTError, jwt
from passlib.context import CryptContext

# ──────────────────────────────────────────
#  CONFIG
# ──────────────────────────────────────────

SECRET_KEY = "banco-python-secret-key-troque-em-producao"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
DATA_FILE = "banco_dados.json"

app = FastAPI(
    title="Banco Python API",
    description="API REST completa para sistema bancário com autenticação JWT.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ──────────────────────────────────────────
#  PERSISTÊNCIA
# ──────────────────────────────────────────

def carregar_dados() -> dict:
    if not os.path.exists(DATA_FILE):
        return {"contas": {}}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def salvar_dados(dados: dict):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


# ──────────────────────────────────────────
#  UTILITÁRIOS
# ──────────────────────────────────────────

def agora() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")

def formatar_cpf(cpf: str) -> str:
    cpf = cpf.replace(".", "").replace("-", "")
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"

def validar_cpf(cpf: str) -> bool:
    cpf = cpf.replace(".", "").replace("-", "").strip()
    if not cpf.isdigit() or len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for i in range(9, 11):
        soma = sum(int(cpf[j]) * ((i + 1) - j) for j in range(i))
        digito = (soma * 10 % 11) % 10
        if digito != int(cpf[i]):
            return False
    return True

def limpar_cpf(cpf: str) -> str:
    return cpf.replace(".", "").replace("-", "").strip()

def gerar_numero_conta(contas: dict) -> str:
    if not contas:
        return "0001-0"
    ultimo = max(int(v["numero_conta"].split("-")[0]) for v in contas.values())
    novo = str(ultimo + 1).zfill(4)
    digito = sum(int(d) for d in novo) % 10
    return f"{novo}-{digito}"

def hash_senha(senha: str) -> str:
    return hashlib.sha256(senha.encode()).hexdigest()

def criar_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def obter_cpf_do_token(token: str = Depends(oauth2_scheme)) -> str:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido ou expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        cpf: str = payload.get("sub")
        if not cpf:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    return cpf

def obter_conta_autenticada(cpf: str = Depends(obter_cpf_do_token)) -> dict:
    dados = carregar_dados()
    conta = dados["contas"].get(cpf)
    if not conta:
        raise HTTPException(status_code=404, detail="Conta não encontrada.")
    if not conta["ativa"]:
        raise HTTPException(status_code=403, detail="Conta encerrada.")
    return {"cpf": cpf, "conta": conta, "dados": dados}


# ──────────────────────────────────────────
#  SCHEMAS — REQUEST
# ──────────────────────────────────────────

class CriarContaRequest(BaseModel):
    nome: str = Field(..., min_length=3, example="João da Silva")
    cpf: str = Field(..., example="529.982.247-25")
    data_nascimento: str = Field(..., example="15/06/1990")
    email: str = Field(..., example="joao@email.com")
    telefone: str = Field(..., example="11999990000")
    tipo: str = Field("Corrente", example="Corrente")
    senha: str = Field(..., min_length=6, example="senha123")
    deposito_inicial: float = Field(0.0, ge=0, example=500.00)

    @field_validator("cpf")
    @classmethod
    def cpf_valido(cls, v):
        cpf = limpar_cpf(v)
        if not validar_cpf(cpf):
            raise ValueError("CPF inválido.")
        return cpf

    @field_validator("nome")
    @classmethod
    def nome_completo(cls, v):
        if len(v.strip().split()) < 2:
            raise ValueError("Informe nome e sobrenome.")
        return v.strip()

    @field_validator("email")
    @classmethod
    def email_valido(cls, v):
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("E-mail inválido.")
        return v.strip()

    @field_validator("tipo")
    @classmethod
    def tipo_valido(cls, v):
        if v not in ("Corrente", "Poupança"):
            raise ValueError("Tipo deve ser 'Corrente' ou 'Poupança'.")
        return v

    @field_validator("data_nascimento")
    @classmethod
    def data_valida(cls, v):
        try:
            dt = datetime.strptime(v, "%d/%m/%Y")
            idade = (datetime.now() - dt).days // 365
            if idade < 18:
                raise ValueError("É necessário ter 18 anos ou mais.")
        except ValueError as e:
            raise e
        return v


class DepositoRequest(BaseModel):
    valor: float = Field(..., gt=0, example=500.00)
    descricao: Optional[str] = Field("Depósito", example="Salário")


class SaqueRequest(BaseModel):
    valor: float = Field(..., gt=0, example=200.00)


class TransferenciaRequest(BaseModel):
    cpf_destino: Optional[str] = Field(None, example="12345678901")
    numero_conta_destino: Optional[str] = Field(None, example="0002-2")
    valor: float = Field(..., gt=0, example=150.00)
    descricao: Optional[str] = Field("Transferência", example="Pagamento")

    @model_validator(mode="after")
    def pelo_menos_um_destino(self):
        if not self.cpf_destino and not self.numero_conta_destino:
            raise ValueError("Informe cpf_destino ou numero_conta_destino.")
        return self


class AlterarSenhaRequest(BaseModel):
    senha_atual: str = Field(..., example="senha123")
    nova_senha: str = Field(..., min_length=6, example="novaSenha456")


class EncerrarContaRequest(BaseModel):
    senha: str = Field(..., example="senha123")
    confirmacao: str = Field(..., example="CONFIRMAR")


# ──────────────────────────────────────────
#  SCHEMAS — RESPONSE
# ──────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    nome: str
    numero_conta: str
    tipo: str

class MovimentacaoResponse(BaseModel):
    tipo: str
    valor: float
    saldo_apos: float
    descricao: str
    data: str

class ContaResponse(BaseModel):
    numero_conta: str
    nome: str
    cpf_formatado: str
    data_nascimento: str
    email: str
    telefone: str
    tipo: str
    saldo: float
    ativa: bool
    data_abertura: str
    limite_cheque_especial: float

class SaldoResponse(BaseModel):
    saldo: float
    limite_cheque_especial: float
    disponivel: float

class MensagemResponse(BaseModel):
    mensagem: str
    saldo: Optional[float] = None


# ──────────────────────────────────────────
#  ROTAS — AUTH
# ──────────────────────────────────────────

@app.post(
    "/auth/login",
    response_model=TokenResponse,
    tags=["Autenticação"],
    summary="Login — obtém token JWT"
)
def login(form: OAuth2PasswordRequestForm = Depends()):
    """
    Autentique-se com CPF (username) e senha para receber um token JWT.
    Use o token no cabeçalho `Authorization: Bearer <token>` nas demais rotas.
    """
    dados = carregar_dados()
    cpf = limpar_cpf(form.username)
    conta = dados["contas"].get(cpf)

    if not conta or hash_senha(form.password) != conta["senha_hash"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="CPF ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not conta["ativa"]:
        raise HTTPException(status_code=403, detail="Conta encerrada.")

    token = criar_token({"sub": cpf})
    return TokenResponse(
        access_token=token,
        nome=conta["nome"],
        numero_conta=conta["numero_conta"],
        tipo=conta["tipo"],
    )


# ──────────────────────────────────────────
#  ROTAS — CONTA
# ──────────────────────────────────────────

@app.post(
    "/contas",
    response_model=ContaResponse,
    status_code=201,
    tags=["Conta"],
    summary="Criar nova conta"
)
def criar_conta(body: CriarContaRequest):
    """Cria uma nova conta bancária. Não requer autenticação."""
    dados = carregar_dados()
    cpf = body.cpf

    if cpf in dados["contas"]:
        raise HTTPException(status_code=409, detail="CPF já cadastrado.")

    deposito = Decimal(str(body.deposito_inicial)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    numero = gerar_numero_conta(dados["contas"])

    conta = {
        "numero_conta": numero,
        "nome": body.nome,
        "cpf": cpf,
        "cpf_formatado": formatar_cpf(cpf),
        "data_nascimento": body.data_nascimento,
        "email": body.email,
        "telefone": body.telefone,
        "tipo": body.tipo,
        "senha_hash": hash_senha(body.senha),
        "saldo": str(deposito),
        "ativa": True,
        "data_abertura": agora(),
        "limite_cheque_especial": "0.00" if body.tipo == "Poupança" else "500.00",
        "extrato": []
    }

    if deposito > 0:
        conta["extrato"].append({
            "tipo": "Depósito",
            "valor": str(deposito),
            "saldo_apos": str(deposito),
            "descricao": "Depósito inicial",
            "data": agora()
        })

    dados["contas"][cpf] = conta
    salvar_dados(dados)

    return _conta_response(conta)


@app.get(
    "/contas/me",
    response_model=ContaResponse,
    tags=["Conta"],
    summary="Dados da minha conta"
)
def minha_conta(ctx: dict = Depends(obter_conta_autenticada)):
    """Retorna todos os dados da conta autenticada."""
    return _conta_response(ctx["conta"])


@app.get(
    "/contas/me/saldo",
    response_model=SaldoResponse,
    tags=["Conta"],
    summary="Consultar saldo"
)
def consultar_saldo(ctx: dict = Depends(obter_conta_autenticada)):
    """Retorna o saldo atual, limite do cheque especial e total disponível."""
    conta = ctx["conta"]
    saldo = float(conta["saldo"])
    limite = float(conta["limite_cheque_especial"])
    return SaldoResponse(saldo=saldo, limite_cheque_especial=limite, disponivel=saldo + limite)


@app.get(
    "/contas/me/extrato",
    response_model=List[MovimentacaoResponse],
    tags=["Conta"],
    summary="Extrato de movimentações"
)
def extrato(limite: int = 20, ctx: dict = Depends(obter_conta_autenticada)):
    """Retorna as últimas N movimentações (padrão: 20)."""
    historico = ctx["conta"]["extrato"][-limite:]
    return [
        MovimentacaoResponse(
            tipo=m["tipo"],
            valor=float(m["valor"]),
            saldo_apos=float(m["saldo_apos"]),
            descricao=m["descricao"],
            data=m["data"],
        )
        for m in reversed(historico)
    ]


@app.patch(
    "/contas/me/senha",
    response_model=MensagemResponse,
    tags=["Conta"],
    summary="Alterar senha"
)
def alterar_senha(body: AlterarSenhaRequest, ctx: dict = Depends(obter_conta_autenticada)):
    """Altera a senha da conta autenticada."""
    conta = ctx["conta"]
    if hash_senha(body.senha_atual) != conta["senha_hash"]:
        raise HTTPException(status_code=400, detail="Senha atual incorreta.")
    conta["senha_hash"] = hash_senha(body.nova_senha)
    salvar_dados(ctx["dados"])
    return MensagemResponse(mensagem="Senha alterada com sucesso.")


@app.delete(
    "/contas/me",
    response_model=MensagemResponse,
    tags=["Conta"],
    summary="Encerrar conta"
)
def encerrar_conta(body: EncerrarContaRequest, ctx: dict = Depends(obter_conta_autenticada)):
    """
    Encerra a conta permanentemente.
    - `confirmacao` deve ser exatamente `"CONFIRMAR"`
    - Não é possível encerrar com saldo negativo
    """
    conta = ctx["conta"]
    saldo = Decimal(conta["saldo"])

    if body.confirmacao != "CONFIRMAR":
        raise HTTPException(status_code=400, detail="Confirmação inválida. Envie 'CONFIRMAR'.")
    if hash_senha(body.senha) != conta["senha_hash"]:
        raise HTTPException(status_code=400, detail="Senha incorreta.")
    if saldo < 0:
        raise HTTPException(status_code=400, detail="Não é possível encerrar conta com saldo negativo.")

    conta["ativa"] = False
    conta["saldo"] = "0.00"
    conta["data_encerramento"] = agora()
    conta["extrato"].append({
        "tipo": "Encerramento",
        "valor": str(saldo),
        "saldo_apos": "0.00",
        "descricao": "Conta encerrada pelo titular",
        "data": agora()
    })
    salvar_dados(ctx["dados"])
    return MensagemResponse(mensagem="Conta encerrada com sucesso.")


# ──────────────────────────────────────────
#  ROTAS — TRANSAÇÕES
# ──────────────────────────────────────────

@app.post(
    "/transacoes/deposito",
    response_model=MensagemResponse,
    tags=["Transações"],
    summary="Realizar depósito"
)
def depositar(body: DepositoRequest, ctx: dict = Depends(obter_conta_autenticada)):
    """Deposita um valor na conta autenticada."""
    conta = ctx["conta"]
    valor = Decimal(str(body.valor)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    novo_saldo = Decimal(conta["saldo"]) + valor

    conta["saldo"] = str(novo_saldo)
    conta["extrato"].append({
        "tipo": "Depósito",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo),
        "descricao": body.descricao or "Depósito",
        "data": agora()
    })
    salvar_dados(ctx["dados"])
    return MensagemResponse(mensagem="Depósito realizado com sucesso.", saldo=float(novo_saldo))


@app.post(
    "/transacoes/saque",
    response_model=MensagemResponse,
    tags=["Transações"],
    summary="Realizar saque"
)
def sacar(body: SaqueRequest, ctx: dict = Depends(obter_conta_autenticada)):
    """
    Saca um valor da conta autenticada.
    Utiliza o cheque especial quando o saldo é insuficiente (apenas Conta Corrente).
    """
    conta = ctx["conta"]
    saldo = Decimal(conta["saldo"])
    limite = Decimal(conta["limite_cheque_especial"])
    disponivel = saldo + limite
    valor = Decimal(str(body.valor)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)

    if valor > disponivel:
        raise HTTPException(
            status_code=400,
            detail=f"Saldo insuficiente. Disponível: R$ {float(disponivel):.2f}"
        )

    novo_saldo = saldo - valor
    conta["saldo"] = str(novo_saldo)
    conta["extrato"].append({
        "tipo": "Saque",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo),
        "descricao": "Saque via API",
        "data": agora()
    })
    salvar_dados(ctx["dados"])

    aviso = " ⚠ Cheque especial ativado." if novo_saldo < 0 else ""
    return MensagemResponse(mensagem=f"Saque realizado com sucesso.{aviso}", saldo=float(novo_saldo))


@app.post(
    "/transacoes/transferencia",
    response_model=MensagemResponse,
    tags=["Transações"],
    summary="Realizar transferência"
)
def transferir(body: TransferenciaRequest, ctx: dict = Depends(obter_conta_autenticada)):
    """
    Transfere valor para outra conta.
    Informe `cpf_destino` **ou** `numero_conta_destino`.
    """
    cpf_origem = ctx["cpf"]
    conta_origem = ctx["conta"]
    dados = ctx["dados"]

    # Localizar destino
    cpf_destino = None
    if body.cpf_destino:
        cpf_destino = limpar_cpf(body.cpf_destino)
    elif body.numero_conta_destino:
        for c_cpf, c in dados["contas"].items():
            if c["numero_conta"] == body.numero_conta_destino:
                cpf_destino = c_cpf
                break

    if not cpf_destino or cpf_destino not in dados["contas"]:
        raise HTTPException(status_code=404, detail="Conta destino não encontrada.")
    if cpf_destino == cpf_origem:
        raise HTTPException(status_code=400, detail="Não é possível transferir para a própria conta.")

    conta_destino = dados["contas"][cpf_destino]
    if not conta_destino["ativa"]:
        raise HTTPException(status_code=400, detail="Conta destino está encerrada.")

    saldo_origem = Decimal(conta_origem["saldo"])
    valor = Decimal(str(body.valor)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)

    if valor > saldo_origem:
        raise HTTPException(
            status_code=400,
            detail=f"Saldo insuficiente. Disponível: R$ {float(saldo_origem):.2f}"
        )

    # Débito
    novo_saldo_origem = saldo_origem - valor
    conta_origem["saldo"] = str(novo_saldo_origem)
    conta_origem["extrato"].append({
        "tipo": "Transferência enviada",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo_origem),
        "descricao": f"{body.descricao} → {conta_destino['nome']} ({conta_destino['numero_conta']})",
        "data": agora()
    })

    # Crédito
    saldo_destino = Decimal(conta_destino["saldo"])
    novo_saldo_destino = saldo_destino + valor
    conta_destino["saldo"] = str(novo_saldo_destino)
    conta_destino["extrato"].append({
        "tipo": "Transferência recebida",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo_destino),
        "descricao": f"{body.descricao} ← {conta_origem['nome']} ({conta_origem['numero_conta']})",
        "data": agora()
    })

    salvar_dados(dados)
    return MensagemResponse(
        mensagem=f"Transferência de R$ {float(valor):.2f} para {conta_destino['nome']} realizada.",
        saldo=float(novo_saldo_origem)
    )


# ──────────────────────────────────────────
#  HELPER
# ──────────────────────────────────────────

def _conta_response(conta: dict) -> ContaResponse:
    return ContaResponse(
        numero_conta=conta["numero_conta"],
        nome=conta["nome"],
        cpf_formatado=conta["cpf_formatado"],
        data_nascimento=conta["data_nascimento"],
        email=conta["email"],
        telefone=conta["telefone"],
        tipo=conta["tipo"],
        saldo=float(conta["saldo"]),
        ativa=conta["ativa"],
        data_abertura=conta["data_abertura"],
        limite_cheque_especial=float(conta["limite_cheque_especial"]),
    )
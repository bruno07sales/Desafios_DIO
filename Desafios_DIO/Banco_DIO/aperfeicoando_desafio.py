"""
╔══════════════════════════════════════════╗
║         BANCO PYTHON - SISTEMA           ║
║         Versão 1.0 - Terminal            ║
╚══════════════════════════════════════════╝
"""

import os
import json
import hashlib
import getpass
from datetime import datetime
from decimal import Decimal, ROUND_DOWN



DATA_FILE = "banco_dados.json"

def limpar_tela():
    os.system("cls" if os.name == "nt" else "clear")

def pausar():
    input("\n  Pressione ENTER para continuar...")

def linha(char="─", largura=50):
    print(f"  {char * largura}")

def cabecalho(titulo):
    limpar_tela()
    linha("═")
    print(f"  {'BANCO PYTHON':^50}")
    linha("═")
    print(f"  {titulo:^50}")
    linha()
    print()

def formatar_moeda(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def formatar_cpf(cpf):
    cpf = cpf.replace(".", "").replace("-", "")
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"

def validar_cpf(cpf):
    cpf = cpf.replace(".", "").replace("-", "").strip()
    if not cpf.isdigit() or len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for i in range(9, 11):
        soma = sum(int(cpf[j]) * ((i + 1) - j) for j in range(i))
        digito = (soma * 10 % 11) % 10
        if digito != int(cpf[i]):
            return False
    return True

def hash_senha(senha):
    return hashlib.sha256(senha.encode()).hexdigest()

def gerar_numero_conta(contas):
    if not contas:
        return "0001-0"
    ultimo = max(int(v["numero_conta"].split("-")[0]) for v in contas.values())
    novo = str(ultimo + 1).zfill(4)
    digito = sum(int(d) for d in novo) % 10
    return f"{novo}-{digito}"

def agora():
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")



#  PERSISTÊNCIA

def carregar_dados():
    if not os.path.exists(DATA_FILE):
        return {"contas": {}, "proxima_transferencia": 1}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def salvar_dados(dados):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)



#  CRIAÇÃO DE CONTA


def criar_conta(dados):
    cabecalho("ABRIR CONTA")

    print("  Preencha os dados para criar sua conta.\n")

    # Nome
    while True:
        nome = input("  Nome completo: ").strip()
        if len(nome.split()) >= 2:
            break
        print("  ⚠ Digite nome e sobrenome.\n")

    # CPF
    while True:
        cpf_raw = input("  CPF (somente números): ").strip()
        cpf = cpf_raw.replace(".", "").replace("-", "")
        if not validar_cpf(cpf):
            print("  ⚠ CPF inválido.\n")
            continue
        if cpf in dados["contas"]:
            print("  ⚠ Já existe uma conta com este CPF.\n")
            continue
        break

    # Data de nascimento
    while True:
        nasc = input("  Data de nascimento (DD/MM/AAAA): ").strip()
        try:
            dt = datetime.strptime(nasc, "%d/%m/%Y")
            idade = (datetime.now() - dt).days // 365
            if idade < 18:
                print("  ⚠ É necessário ter 18 anos ou mais.\n")
                continue
            break
        except ValueError:
            print("  ⚠ Data inválida.\n")

    # Email
    while True:
        email = input("  E-mail: ").strip()
        if "@" in email and "." in email.split("@")[-1]:
            break
        print("  ⚠ E-mail inválido.\n")

    # Telefone
    telefone = input("  Telefone (com DDD): ").strip()

    # Tipo de conta
    print("\n  Tipo de conta:")
    print("  [1] Conta Corrente")
    print("  [2] Conta Poupança")
    tipo_op = input("\n  Escolha: ").strip()
    tipo = "Corrente" if tipo_op != "2" else "Poupança"

    # Senha
    while True:
        senha = getpass.getpass("  Senha (mín. 6 caracteres): ")
        if len(senha) < 6:
            print("  ⚠ Senha muito curta.\n")
            continue
        confirma = getpass.getpass("  Confirme a senha: ")
        if senha != confirma:
            print("  ⚠ Senhas não conferem.\n")
            continue
        break

    # Depósito inicial
    while True:
        dep_str = input("  Depósito inicial (R$): ").strip().replace(",", ".")
        try:
            deposito = Decimal(dep_str).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            if deposito < Decimal("0"):
                print("  ⚠ Valor não pode ser negativo.\n")
                continue
            break
        except Exception:
            print("  ⚠ Valor inválido.\n")

    # Montar conta
    numero = gerar_numero_conta(dados["contas"])
    conta = {
        "numero_conta": numero,
        "nome": nome,
        "cpf": cpf,
        "cpf_formatado": formatar_cpf(cpf),
        "data_nascimento": nasc,
        "email": email,
        "telefone": telefone,
        "tipo": tipo,
        "senha_hash": hash_senha(senha),
        "saldo": str(deposito),
        "ativa": True,
        "data_abertura": agora(),
        "limite_cheque_especial": "0.00" if tipo == "Poupança" else "500.00",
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

    linha()
    print(f"\n  ✅ Conta criada com sucesso!")
    print(f"\n  Nome:          {nome}")
    print(f"  CPF:           {formatar_cpf(cpf)}")
    print(f"  Nº da conta:   {numero}")
    print(f"  Tipo:          {tipo}")
    print(f"  Saldo inicial: {formatar_moeda(float(deposito))}")
    linha()
    pausar()


#  LOGIN

def login(dados):
    cabecalho("ACESSAR MINHA CONTA")

    cpf_raw = input("  CPF: ").strip()
    cpf = cpf_raw.replace(".", "").replace("-", "")

    if cpf not in dados["contas"]:
        print("\n  ❌ Conta não encontrada.")
        pausar()
        return None

    conta = dados["contas"][cpf]

    if not conta["ativa"]:
        print("\n  ❌ Esta conta está encerrada.")
        pausar()
        return None

    senha = getpass.getpass("  Senha: ")
    if hash_senha(senha) != conta["senha_hash"]:
        print("\n  ❌ Senha incorreta.")
        pausar()
        return None

    return cpf


#  MENU DA CONTA

def menu_conta(dados, cpf):
    while True:
        conta = dados["contas"][cpf]
        saldo = Decimal(conta["saldo"])

        cabecalho(f"Olá, {conta['nome'].split()[0]}!")
        print(f"  Conta Nº:  {conta['numero_conta']}  ({conta['tipo']})")
        print(f"  Saldo:     {formatar_moeda(float(saldo))}")
        linha()
        print()
        print("  [1] Depositar")
        print("  [2] Sacar")
        print("  [3] Transferir")
        print("  [4] Extrato")
        print("  [5] Dados da Conta")
        print("  [6] Alterar Senha")
        print("  [7] Encerrar Conta")
        print("  [0] Sair")
        print()

        op = input("  Opção: ").strip()

        if op == "1":
            depositar(dados, cpf)
        elif op == "2":
            sacar(dados, cpf)
        elif op == "3":
            transferir(dados, cpf)
        elif op == "4":
            extrato(dados, cpf)
        elif op == "5":
            dados_conta(dados, cpf)
        elif op == "6":
            alterar_senha(dados, cpf)
        elif op == "7":
            if encerrar_conta(dados, cpf):
                return
        elif op == "0":
            break
        else:
            print("\n  ⚠ Opção inválida.")
            pausar()


#  OPERAÇÕES

def depositar(dados, cpf):
    cabecalho("DEPÓSITO")
    conta = dados["contas"][cpf]
    saldo = Decimal(conta["saldo"])
    print(f"  Saldo atual: {formatar_moeda(float(saldo))}\n")

    while True:
        val_str = input("  Valor a depositar (R$): ").strip().replace(",", ".")
        try:
            valor = Decimal(val_str).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            if valor <= 0:
                print("  ⚠ Valor deve ser positivo.\n")
                continue
            break
        except Exception:
            print("  ⚠ Valor inválido.\n")

    descricao = input("  Descrição (opcional): ").strip() or "Depósito"

    novo_saldo = saldo + valor
    conta["saldo"] = str(novo_saldo)
    conta["extrato"].append({
        "tipo": "Depósito",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo),
        "descricao": descricao,
        "data": agora()
    })

    salvar_dados(dados)
    print(f"\n  ✅ Depósito de {formatar_moeda(float(valor))} realizado!")
    print(f"  Novo saldo: {formatar_moeda(float(novo_saldo))}")
    pausar()


def sacar(dados, cpf):
    cabecalho("SAQUE")
    conta = dados["contas"][cpf]
    saldo = Decimal(conta["saldo"])
    limite = Decimal(conta["limite_cheque_especial"])
    disponivel = saldo + limite

    print(f"  Saldo atual:       {formatar_moeda(float(saldo))}")
    if limite > 0:
        print(f"  Cheque especial:   {formatar_moeda(float(limite))}")
        print(f"  Limite disponível: {formatar_moeda(float(disponivel))}")
    print()

    while True:
        val_str = input("  Valor a sacar (R$): ").strip().replace(",", ".")
        try:
            valor = Decimal(val_str).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            if valor <= 0:
                print("  ⚠ Valor deve ser positivo.\n")
                continue
            if valor > disponivel:
                print(f"  ⚠ Saldo insuficiente. Disponível: {formatar_moeda(float(disponivel))}\n")
                continue
            break
        except Exception:
            print("  ⚠ Valor inválido.\n")

    novo_saldo = saldo - valor
    conta["saldo"] = str(novo_saldo)
    conta["extrato"].append({
        "tipo": "Saque",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo),
        "descricao": "Saque no caixa",
        "data": agora()
    })

    salvar_dados(dados)
    print(f"\n  ✅ Saque de {formatar_moeda(float(valor))} realizado!")
    print(f"  Novo saldo: {formatar_moeda(float(novo_saldo))}")
    if novo_saldo < 0:
        print(f"  ⚠ Você está usando o cheque especial!")
    pausar()


def transferir(dados, cpf):
    cabecalho("TRANSFERÊNCIA")
    conta_origem = dados["contas"][cpf]
    saldo = Decimal(conta_origem["saldo"])

    print(f"  Sua conta:   {conta_origem['numero_conta']}")
    print(f"  Saldo atual: {formatar_moeda(float(saldo))}\n")

    print("  Buscar destinatário por:")
    print("  [1] CPF")
    print("  [2] Número da conta")
    op = input("\n  Opção: ").strip()

    cpf_destino = None
    if op == "1":
        cpf_raw = input("  CPF do destinatário: ").strip()
        cpf_destino = cpf_raw.replace(".", "").replace("-", "")
    elif op == "2":
        num = input("  Número da conta: ").strip()
        for c_cpf, c in dados["contas"].items():
            if c["numero_conta"] == num:
                cpf_destino = c_cpf
                break

    if not cpf_destino or cpf_destino not in dados["contas"]:
        print("\n  ❌ Destinatário não encontrado.")
        pausar()
        return

    if cpf_destino == cpf:
        print("\n  ❌ Não é possível transferir para a própria conta.")
        pausar()
        return

    conta_destino = dados["contas"][cpf_destino]
    if not conta_destino["ativa"]:
        print("\n  ❌ A conta do destinatário está encerrada.")
        pausar()
        return

    print(f"\n  Destinatário: {conta_destino['nome']}")
    print(f"  Conta:        {conta_destino['numero_conta']} ({conta_destino['tipo']})")

    while True:
        val_str = input("\n  Valor a transferir (R$): ").strip().replace(",", ".")
        try:
            valor = Decimal(val_str).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            if valor <= 0:
                print("  ⚠ Valor deve ser positivo.\n")
                continue
            if valor > saldo:
                print(f"  ⚠ Saldo insuficiente.\n")
                continue
            break
        except Exception:
            print("  ⚠ Valor inválido.\n")

    descricao = input("  Descrição (opcional): ").strip() or "Transferência"

    confirma = input(f"\n  Confirmar transferência de {formatar_moeda(float(valor))} para {conta_destino['nome']}? (S/N): ").strip().upper()
    if confirma != "S":
        print("\n  Transferência cancelada.")
        pausar()
        return

    novo_saldo_origem = saldo - valor
    conta_origem["saldo"] = str(novo_saldo_origem)
    conta_origem["extrato"].append({
        "tipo": "Transferência enviada",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo_origem),
        "descricao": f"{descricao} → {conta_destino['nome']} ({conta_destino['numero_conta']})",
        "data": agora()
    })

    saldo_destino = Decimal(conta_destino["saldo"])
    novo_saldo_destino = saldo_destino + valor
    conta_destino["saldo"] = str(novo_saldo_destino)
    conta_destino["extrato"].append({
        "tipo": "Transferência recebida",
        "valor": str(valor),
        "saldo_apos": str(novo_saldo_destino),
        "descricao": f"{descricao} ← {conta_origem['nome']} ({conta_origem['numero_conta']})",
        "data": agora()
    })

    salvar_dados(dados)
    print(f"\n  ✅ Transferência de {formatar_moeda(float(valor))} realizada!")
    print(f"  Novo saldo: {formatar_moeda(float(novo_saldo_origem))}")
    pausar()


def extrato(dados, cpf):
    cabecalho("EXTRATO")
    conta = dados["contas"][cpf]
    historico = conta["extrato"]

    if not historico:
        print("  Nenhuma movimentação registrada.")
        pausar()
        return

    print(f"  Conta Nº {conta['numero_conta']} — {conta['nome']}\n")

    ultimas = historico[-20:]
    for mov in reversed(ultimas):
        tipo = mov["tipo"]
        valor = float(mov["valor"])
        saldo_apos = float(mov["saldo_apos"])
        data = mov["data"]
        desc = mov["descricao"]

        if "recebida" in tipo.lower() or "depósito" in tipo.lower():
            sinal = "+"
            cor = "  [+]"
        else:
            sinal = "-"
            cor = "  [-]"

        print(f"{cor} {tipo}")
        print(f"      {desc}")
        print(f"      Valor: {sinal}{formatar_moeda(valor)}  |  Saldo: {formatar_moeda(saldo_apos)}")
        print(f"      {data}")
        linha("-", 48)

    print(f"\n  Saldo atual: {formatar_moeda(float(conta['saldo']))}")
    pausar()


def dados_conta(dados, cpf):
    cabecalho("DADOS DA CONTA")
    conta = dados["contas"][cpf]
    print(f"  Nome:          {conta['nome']}")
    print(f"  CPF:           {conta['cpf_formatado']}")
    print(f"  Nascimento:    {conta['data_nascimento']}")
    print(f"  E-mail:        {conta['email']}")
    print(f"  Telefone:      {conta['telefone']}")
    print(f"  Nº da conta:   {conta['numero_conta']}")
    print(f"  Tipo:          {conta['tipo']}")
    print(f"  Abertura:      {conta['data_abertura']}")
    print(f"  Saldo:         {formatar_moeda(float(conta['saldo']))}")
    if conta['tipo'] == "Corrente":
        print(f"  Cheque esp.:   {formatar_moeda(float(conta['limite_cheque_especial']))}")
    print(f"  Status:        {'✅ Ativa' if conta['ativa'] else '❌ Encerrada'}")
    pausar()


def alterar_senha(dados, cpf):
    cabecalho("ALTERAR SENHA")
    conta = dados["contas"][cpf]

    senha_atual = getpass.getpass("  Senha atual: ")
    if hash_senha(senha_atual) != conta["senha_hash"]:
        print("\n  ❌ Senha incorreta.")
        pausar()
        return

    while True:
        nova = getpass.getpass("  Nova senha (mín. 6 caracteres): ")
        if len(nova) < 6:
            print("  ⚠ Senha muito curta.\n")
            continue
        confirma = getpass.getpass("  Confirme a nova senha: ")
        if nova != confirma:
            print("  ⚠ Senhas não conferem.\n")
            continue
        break

    conta["senha_hash"] = hash_senha(nova)
    salvar_dados(dados)
    print("\n  ✅ Senha alterada com sucesso!")
    pausar()


def encerrar_conta(dados, cpf):
    cabecalho("ENCERRAR CONTA")
    conta = dados["contas"][cpf]
    saldo = Decimal(conta["saldo"])

    print("  ⚠ ATENÇÃO: Esta ação é irreversível!\n")

    if saldo > 0:
        print(f"  Você possui saldo de {formatar_moeda(float(saldo))}.")
        print("  O saldo será zerado ao encerrar a conta.\n")
    elif saldo < 0:
        print(f"  ⚠ Você possui saldo NEGATIVO de {formatar_moeda(float(saldo))}.")
        print("  Não é possível encerrar a conta com saldo negativo.\n")
        pausar()
        return False

    confirma = input("  Digite 'CONFIRMAR' para encerrar: ").strip()
    if confirma != "CONFIRMAR":
        print("\n  Operação cancelada.")
        pausar()
        return False

    senha = getpass.getpass("  Confirme sua senha: ")
    if hash_senha(senha) != conta["senha_hash"]:
        print("\n  ❌ Senha incorreta.")
        pausar()
        return False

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

    salvar_dados(dados)
    print("\n  ✅ Conta encerrada. Até logo!")
    pausar()
    return True


#  MENU PRINCIPAL

def menu_principal():
    dados = carregar_dados()

    while True:
        cabecalho("BEM-VINDO")
        print("  [1] Criar nova conta")
        print("  [2] Acessar minha conta")
        print("  [0] Sair")
        print()

        op = input("  Opção: ").strip()

        if op == "1":
            criar_conta(dados)
            dados = carregar_dados()
        elif op == "2":
            cpf = login(dados)
            if cpf:
                menu_conta(dados, cpf)
                dados = carregar_dados()
        elif op == "0":
            cabecalho("ATÉ LOGO!")
            print("  Obrigado por usar o Banco Python.\n")
            break
        else:
            print("\n  ⚠ Opção inválida.")
            pausar()


#  ENTRADA

if __name__ == "__main__":
    menu_principal()
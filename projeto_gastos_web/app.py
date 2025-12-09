import sqlite3
import time
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
import os

# Caminho absoluto para funcionar no servidor
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_NAME = os.path.join(BASE_DIR, "banco_gastos.db")

app = Flask(__name__)
app.secret_key = "chave_secreta_segura"

# Nome do arquivo do banco de dados
DB_NAME = "banco_gastos.db"

# --- ESTRUTURA DE DADOS (Classe) ---
class Gasto:
    def __init__(self, id, data, descricao, valor):
        self.id = id
        self.data = data
        self.descricao = descricao
        self.valor = float(valor)

# Variáveis globais para manipulação em memória (Algoritmos)
gastos = []
esta_ordenado = False

# --- FUNÇÕES DE BANCO DE DADOS (SQLite) ---

def init_db():
    """Cria a tabela se não existir"""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor REAL NOT NULL
            )
        ''')
        conn.commit()

def carregar_dados_do_banco():
    """Lê do banco e joga para a lista em memória (para os algoritmos funcionarem)"""
    global gastos, esta_ordenado
    gastos = [] # Limpa a lista da memória
    
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, data, descricao, valor FROM gastos")
        rows = cursor.fetchall()
        
        for row in rows:
            # row[0]=id, row[1]=data, row[2]=desc, row[3]=valor
            gastos.append(Gasto(row[0], row[1], row[2], row[3]))
    
    # Ao carregar do banco, a ordem é de inserção (ID), então não está ordenado por valor
    esta_ordenado = False

# --- FUNÇÕES AUXILIARES ---
def formatar_moeda_br(valor):
    return f"{valor:,.2f}".replace(',', 'v').replace('.', ',').replace('v', '.')

def converter_input_float(valor_str):
    if not valor_str: return 0.0
    clean = valor_str.replace('.', '').replace(',', '.')
    return float(clean)

# --- ALGORITMOS (Mantidos para fins educacionais) ---
def quick_sort(lista):
    if len(lista) <= 1: return lista
    pivot = lista[len(lista) // 2]
    left = [x for x in lista if x.valor < pivot.valor]
    middle = [x for x in lista if x.valor == pivot.valor]
    right = [x for x in lista if x.valor > pivot.valor]
    return quick_sort(left) + middle + quick_sort(right)

def busca_binaria(lista, alvo):
    inicio = 0
    fim = len(lista) - 1
    while inicio <= fim:
        meio = (inicio + fim) // 2
        valor_meio = lista[meio].valor
        if abs(valor_meio - alvo) < 0.001:
            return meio
        elif valor_meio < alvo:
            inicio = meio + 1
        else:
            fim = meio - 1     
    return -1

# --- ROTAS ---

@app.route('/')
def index():
    # Prepara dados para exibição
    lista_exibicao = []
    total = 0
    for g in gastos:
        lista_exibicao.append({
            'data': g.data,
            'desc': g.descricao,
            'valor_fmt': formatar_moeda_br(g.valor)
        })
        total += g.valor
    
    return render_template('index.html', gastos=lista_exibicao, total=formatar_moeda_br(total), ordenado=esta_ordenado)

@app.route('/adicionar', methods=['POST'])
def adicionar():
    descricao = request.form['descricao']
    valor_str = request.form['valor']
    data_input = request.form['data_gasto'] # YYYY-MM-DD

    try:
        # Formata data
        data_obj = datetime.strptime(data_input, '%Y-%m-%d')
        data_fmt = data_obj.strftime("%d/%m/%Y")
        
        # Converte valor
        valor = converter_input_float(valor_str)
        
        if valor > 100000.00:
            flash("Erro: Valor máximo R$ 100.000,00", "danger")
        else:
            # --- INSERÇÃO NO SQLITE ---
            with sqlite3.connect(DB_NAME) as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO gastos (data, descricao, valor) VALUES (?, ?, ?)", 
                               (data_fmt, descricao, valor))
                conn.commit()
            
            # Recarrega a lista em memória para incluir o novo item
            carregar_dados_do_banco()
            flash("Gasto salvo no banco de dados!", "success")
            
    except ValueError:
        flash("Erro: Dados inválidos.", "danger")
    
    return redirect(url_for('index'))

@app.route('/ordenar')
def ordenar():
    global gastos, esta_ordenado
    if gastos:
        inicio = time.time()
        # Aqui ordenamos apenas a LISTA EM MEMÓRIA (Python)
        # O banco de dados continua intacto (ordem de ID)
        gastos = quick_sort(gastos)
        fim = time.time()
        
        esta_ordenado = True
        tempo = (fim - inicio) * 1000
        flash(f"Lista em memória ordenada (Quick Sort) em {tempo:.4f} ms!", "info")
    return redirect(url_for('index'))

@app.route('/buscar', methods=['POST'])
def buscar():
    if not esta_ordenado:
        flash("Ordene a lista antes de buscar (Busca Binária exige ordem).", "warning")
        return redirect(url_for('index'))
    
    valor_str = request.form['busca']
    try:
        alvo = converter_input_float(valor_str)
        inicio = time.time()
        idx = busca_binaria(gastos, alvo)
        tempo = (time.time() - inicio) * 1000
        
        if idx != -1:
            item = gastos[idx]
            msg = f"ENCONTRADO: {item.descricao} - R$ {formatar_moeda_br(item.valor)} | Data: {item.data}"
            flash(f"{msg} (Tempo: {tempo:.4f} ms)", "success")
        else:
            flash(f"Valor R$ {formatar_moeda_br(alvo)} não encontrado.", "danger")
            
    except ValueError:
        flash("Valor inválido.", "danger")
        
    return redirect(url_for('index'))

@app.route('/limpar')
def limpar():
    # --- DELETAR TUDO NO SQLITE ---
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM gastos") # Limpa a tabela
        conn.commit()
    
    carregar_dados_do_banco() # Limpa a memória também
    flash("Banco de dados limpo com sucesso.", "secondary")
    return redirect(url_for('index'))

# --- INICIALIZAÇÃO ---
if __name__ == '__main__':
    # 1. Garante que o banco existe
    init_db()
    # 2. Carrega os dados existentes para a memória
    carregar_dados_do_banco()
    
    app.run(debug=True, host='0.0.0.0', port=5000)
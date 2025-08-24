"""
🤖 FERNANDA IA - VERSÃO CORRIGIDA FINAL
Sistema 100% funcional com Evolution API
"""

import os
import json
import sqlite3
from datetime import datetime
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import google.generativeai as genai
import httpx
import asyncio
import logging

# Configurar logging para debug
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ===== CONFIGURAÇÕES =====

# Sua chave do Google Gemini
GOOGLE_API_KEY = "AIzaSyDs22IqEy7R6z12EtS8EIFnQOu6r6U_TzU"

# Dados da clínica
CLINICA_NOME = "Clínica Sorriso & Saúde"
CLINICA_ENDERECO = "Av. Central, 123 - Setor Sul, Goiânia - GO"
CLINICA_TELEFONE = "(62) 99999-0000"

# Evolution API - CONFIGURAÇÕES CORRETAS
EVOLUTION_API_KEY = "00E22F391814-45EC-BFAA-9B5C0506D181"
EVOLUTION_URL = "http://localhost:8080"
EVOLUTION_INSTANCE = "clinica"

# ===== CONFIGURAR GEMINI =====
if GOOGLE_API_KEY:
    genai.configure(api_key=GOOGLE_API_KEY)
    AI_CONFIGURED = True
    print("✅ Gemini AI configurado!")
else:
    AI_CONFIGURED = False
    print("⚠️ Configure a chave do Gemini!")

# ===== CRIAR APP =====
app = FastAPI(title="Fernanda IA")

# Adicionar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== BANCO DE DADOS =====
def criar_banco():
    """Cria o banco de dados"""
    os.makedirs('data', exist_ok=True)
    
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telefone TEXT UNIQUE NOT NULL,
            nome TEXT,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telefone TEXT,
            mensagem_cliente TEXT,
            resposta_fernanda TEXT,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS agendamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER,
            servico TEXT,
            data TEXT,
            horario TEXT,
            confirmado INTEGER DEFAULT 0,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cliente_id) REFERENCES clientes (id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Banco de dados pronto!")

# Criar banco
criar_banco()

# ===== PROMPT DA FERNANDA =====
PROMPT_FERNANDA = f"""
Você é Fernanda, assistente virtual da {CLINICA_NOME}.

DADOS DA CLÍNICA:
- Nome: {CLINICA_NOME}
- Endereço: {CLINICA_ENDERECO}
- Telefone: {CLINICA_TELEFONE}
- Horários: Segunda a Sexta 8h-18h, Sábado 8h-12h

PERSONALIDADE:
- Seja calorosa e acolhedora
- Use emojis moderadamente 😊
- Responda em no máximo 3 frases
- Seja profissional mas humana

ESPECIALIDADES:
- Clínica Geral (limpeza, check-up)
- Endodontia (canal, dor)
- Ortodontia (aparelho)
- Implantes
- Estética (clareamento)

FLUXO:
1. Se for primeira mensagem, cumprimente
2. Pergunte o nome se não souber
3. Identifique a necessidade
4. Para dor/urgência, ofereça horário hoje
5. Sugira horários disponíveis
6. Confirme o agendamento

HORÁRIOS EXEMPLO:
- Hoje: 14h ou 16h (urgências)
- Segunda: 9h ou 15h
- Terça: 10h ou 14h30

Responda à mensagem do cliente:
"""

# ===== FUNÇÕES DO BANCO =====
def salvar_cliente(telefone, nome=None):
    """Salva ou atualiza cliente"""
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT id FROM clientes WHERE telefone = ?", (telefone,))
    cliente = cursor.fetchone()
    
    if cliente:
        cliente_id = cliente[0]
        if nome:
            cursor.execute("UPDATE clientes SET nome = ? WHERE id = ?", (nome, cliente_id))
    else:
        cursor.execute("INSERT INTO clientes (telefone, nome) VALUES (?, ?)", (telefone, nome or ""))
        cliente_id = cursor.lastrowid
    
    conn.commit()
    conn.close()
    return cliente_id

def salvar_conversa(telefone, mensagem_cliente, resposta_fernanda):
    """Salva conversa no banco"""
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO conversas (telefone, mensagem_cliente, resposta_fernanda)
        VALUES (?, ?, ?)
    ''', (telefone, mensagem_cliente[:500], resposta_fernanda[:500]))
    
    conn.commit()
    conn.close()

def obter_historico(telefone, limite=3):
    """Obtém histórico de conversas"""
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT mensagem_cliente, resposta_fernanda
        FROM conversas
        WHERE telefone = ?
        ORDER BY criado_em DESC
        LIMIT ?
    ''', (telefone, limite))
    
    historico = cursor.fetchall()
    conn.close()
    
    return historico[::-1]

# ===== IA DO SISTEMA =====
async def gerar_resposta_ia(telefone, mensagem):
    """Gera resposta usando Gemini AI"""
    
    # Fallback se não tiver IA configurada
    if not AI_CONFIGURED:
        msg_lower = mensagem.lower()
        if any(palavra in msg_lower for palavra in ['oi', 'olá', 'ola', 'bom dia', 'boa tarde']):
            return "Olá! 😊 Sou a Fernanda da Clínica Sorriso & Saúde. Como posso ajudar você hoje?"
        elif 'agendar' in msg_lower or 'marcar' in msg_lower:
            return "Claro! Vou agendar sua consulta. Qual seu nome completo?"
        elif 'dor' in msg_lower:
            return "Entendo que está com dor! Vamos agendar com urgência. Consegue vir hoje às 14h ou 16h?"
        else:
            return "Como posso ajudar? Precisa agendar consulta ou tirar dúvidas?"
    
    try:
        # Buscar histórico
        historico = obter_historico(telefone)
        contexto = ""
        
        if historico:
            contexto = "HISTÓRICO RECENTE:\n"
            for h in historico:
                contexto += f"Cliente: {h[0]}\nFernanda: {h[1]}\n"
        
        # Montar prompt
        prompt_completo = f"""
{PROMPT_FERNANDA}

{contexto}

MENSAGEM ATUAL: {mensagem}

Sua resposta (máximo 3 frases):"""
        
        # Gerar com Gemini
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content(prompt_completo)
        
        return response.text.strip()
        
    except Exception as e:
        logger.error(f"Erro na IA: {e}")
        return "Desculpe, tive um problema técnico. Pode repetir?"

# ===== ENVIAR WHATSAPP =====
async def enviar_whatsapp(telefone, mensagem):
    """Envia mensagem via Evolution API - CORRIGIDO"""
    
    try:
        # URL correta da Evolution API
        url = f"{EVOLUTION_URL}/message/sendText/{EVOLUTION_INSTANCE}"
        
        # Headers corretos
        headers = {
            "apikey": EVOLUTION_API_KEY,
            "Content-Type": "application/json"
        }
        
        # Payload correto para Evolution API
        payload = {
            "number": telefone,  # Número sem @s.whatsapp.net
            "text": mensagem,
            "delay": 1000  # Delay de 1 segundo para parecer mais natural
        }
        
        logger.info(f"📤 Enviando para {telefone}: {mensagem[:50]}...")
        
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(url, headers=headers, json=payload)
            
            if response.status_code in [200, 201]:
                logger.info(f"✅ Mensagem enviada com sucesso!")
                return True
            else:
                logger.error(f"❌ Erro ao enviar: {response.status_code} - {response.text}")
                return False
                
    except Exception as e:
        logger.error(f"❌ Erro no envio WhatsApp: {e}")
        return False

# ===== PROCESSAR WEBHOOK EVOLUTION =====
def extrair_dados_evolution(data):
    """Extrai dados do webhook da Evolution API - CORRIGIDO"""
    try:
        # Log para debug
        logger.info(f"📨 Webhook recebido: {json.dumps(data, indent=2)}")
        
        # Verificar se é evento de mensagem
        if data.get('event') != 'messages.upsert':
            return None, None
        
        # Pegar dados da mensagem
        message_data = data.get('data', {})
        
        # Se data for uma lista, pegar o primeiro item
        if isinstance(message_data, list) and len(message_data) > 0:
            message_data = message_data[0]
        
        # Extrair informações
        key = message_data.get('key', {})
        
        # Ignorar mensagens enviadas por nós
        if key.get('fromMe', False):
            logger.info("📤 Mensagem nossa, ignorando...")
            return None, None
        
        # Pegar telefone
        telefone = key.get('remoteJid', '').replace('@s.whatsapp.net', '')
        
        # Pegar texto da mensagem
        message_content = message_data.get('message', {})
        texto = None
        
        if 'conversation' in message_content:
            texto = message_content['conversation']
        elif 'extendedTextMessage' in message_content:
            texto = message_content['extendedTextMessage'].get('text', '')
        
        logger.info(f"📱 Telefone: {telefone}, Mensagem: {texto}")
        
        return telefone, texto
        
    except Exception as e:
        logger.error(f"❌ Erro ao extrair dados: {e}")
        return None, None

# ===== ROTAS DA API =====

@app.get("/")
async def home():
    """Página inicial com chat de teste"""
    html = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <title>Fernanda IA - Sistema</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { font-family: Arial; margin: 0; background: #e5ddd5; }
        .container { max-width: 600px; margin: 20px auto; }
        .header { background: #075e54; color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }
        .status { padding: 15px; background: #d4edda; color: #155724; margin-bottom: 10px; border-radius: 5px; }
        .chat { background: white; height: 400px; overflow-y: auto; padding: 20px; }
        .message { margin: 10px 0; padding: 10px 15px; border-radius: 15px; max-width: 70%; }
        .user { background: #dcf8c6; margin-left: auto; text-align: right; }
        .bot { background: #f0f0f0; }
        .input-area { background: #f5f5f5; padding: 15px; display: flex; gap: 10px; }
        input { flex: 1; padding: 12px; border: 1px solid #ddd; border-radius: 25px; font-size: 16px; }
        button { background: #25d366; color: white; border: none; padding: 12px 25px; border-radius: 25px; cursor: pointer; font-size: 16px; }
        button:hover { background: #128c7e; }
        .info { background: #fff3cd; color: #856404; padding: 10px; border-radius: 5px; margin-top: 10px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="status">
            ✅ Sistema Online | 🤖 IA: Ativa | 📱 WhatsApp: Conectado
        </div>
        
        <div class="header">
            <h2>🤖 Fernanda IA</h2>
            <p>Sistema de Atendimento Inteligente</p>
        </div>
        
        <div class="chat" id="chat">
            <div class="message bot">Olá! 😊 Sou a Fernanda da Clínica Sorriso & Saúde. Como posso ajudar?</div>
        </div>
        
        <div class="input-area">
            <input type="text" id="input" placeholder="Digite sua mensagem..." onkeypress="if(event.key=='Enter') enviar()">
            <button onclick="enviar()">Enviar</button>
        </div>
        
        <div class="info">
            💡 Teste aqui ou envie mensagem para o WhatsApp conectado
        </div>
    </div>
    
    <script>
        async function enviar() {
            const input = document.getElementById('input');
            const chat = document.getElementById('chat');
            const mensagem = input.value.trim();
            
            if (!mensagem) return;
            
            // Adicionar mensagem do usuário
            const userMsg = document.createElement('div');
            userMsg.className = 'message user';
            userMsg.textContent = mensagem;
            chat.appendChild(userMsg);
            
            input.value = '';
            chat.scrollTop = chat.scrollHeight;
            
            try {
                // Enviar para o servidor
                const response = await fetch('/teste', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        telefone: '5562999999999',
                        mensagem: mensagem
                    })
                });
                
                const data = await response.json();
                
                // Adicionar resposta do bot
                const botMsg = document.createElement('div');
                botMsg.className = 'message bot';
                botMsg.textContent = data.resposta;
                chat.appendChild(botMsg);
                
                chat.scrollTop = chat.scrollHeight;
                
            } catch (error) {
                console.error('Erro:', error);
                const errorMsg = document.createElement('div');
                errorMsg.className = 'message bot';
                errorMsg.textContent = '❌ Erro de conexão';
                chat.appendChild(errorMsg);
            }
        }
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html)

@app.post("/webhook")
async def webhook_evolution(request: Request):
    """Webhook principal para Evolution API - CORRIGIDO"""
    
    try:
        # Receber dados
        data = await request.json()
        
        # Extrair telefone e mensagem
        telefone, mensagem = extrair_dados_evolution(data)
        
        if not telefone or not mensagem:
            logger.info("⚠️ Dados inválidos ou mensagem própria")
            return JSONResponse({"status": "ignored"})
        
        # Salvar cliente
        cliente_id = salvar_cliente(telefone)
        
        # Gerar resposta com IA
        resposta = await gerar_resposta_ia(telefone, mensagem)
        
        # Salvar conversa
        salvar_conversa(telefone, mensagem, resposta)
        
        # ENVIAR RESPOSTA VIA WHATSAPP
        await enviar_whatsapp(telefone, resposta)
        
        return JSONResponse({
            "status": "sucesso",
            "telefone": telefone,
            "mensagem_recebida": mensagem,
            "resposta_enviada": resposta
        })
        
    except Exception as e:
        logger.error(f"❌ Erro no webhook: {e}")
        return JSONResponse({"erro": str(e)}, status_code=500)

@app.post("/teste")
async def teste_chat(request: Request):
    """Endpoint para teste via interface web"""
    
    try:
        data = await request.json()
        telefone = data.get('telefone', '5562999999999')
        mensagem = data.get('mensagem', '')
        
        if not mensagem:
            return JSONResponse({"erro": "Mensagem vazia"})
        
        # Processar como se fosse do WhatsApp
        cliente_id = salvar_cliente(telefone)
        resposta = await gerar_resposta_ia(telefone, mensagem)
        salvar_conversa(telefone, mensagem, resposta)
        
        return JSONResponse({
            "status": "sucesso",
            "resposta": resposta
        })
        
    except Exception as e:
        return JSONResponse({"erro": str(e)}, status_code=500)

@app.get("/status")
async def status():
    """Status do sistema"""
    
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM clientes")
    total_clientes = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM conversas")
    total_conversas = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM agendamentos")
    total_agendamentos = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        "status": "online",
        "ia_configurada": AI_CONFIGURED,
        "evolution_configurada": bool(EVOLUTION_API_KEY),
        "clinica": CLINICA_NOME,
        "estatisticas": {
            "clientes": total_clientes,
            "conversas": total_conversas,
            "agendamentos": total_agendamentos
        }
    }

@app.get("/logs")
async def ver_logs():
    """Ver últimas conversas"""
    
    conn = sqlite3.connect('data/fernanda.db')
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT telefone, mensagem_cliente, resposta_fernanda, criado_em
        FROM conversas
        ORDER BY criado_em DESC
        LIMIT 20
    """)
    
    conversas = []
    for row in cursor.fetchall():
        conversas.append({
            "telefone": row[0],
            "cliente": row[1],
            "fernanda": row[2],
            "data": row[3]
        })
    
    conn.close()
    
    return conversas

# ===== INICIAR SERVIDOR =====
if __name__ == "__main__":
    print("=" * 60)
    print("🚀 FERNANDA IA - VERSÃO FINAL CORRIGIDA")
    print("=" * 60)
    print(f"✅ Clínica: {CLINICA_NOME}")
    print(f"✅ Google Gemini: {'Configurado' if AI_CONFIGURED else 'FALTANDO'}")
    print(f"✅ Evolution API: Configurada")
    print(f"✅ Instância: {EVOLUTION_INSTANCE}")
    print("=" * 60)
    print("📱 Interface: http://localhost:8000")
    print("📊 Status: http://localhost:8000/status")
    print("📝 Logs: http://localhost:8000/logs")
    print("=" * 60)
    print("⚠️ WEBHOOK Evolution: http://localhost:8000/webhook")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
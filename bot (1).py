import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput, Select
import json, os, asyncio
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ─────────────────── CONFIG ───────────────────
PREFIXO_BOT = "."
ARQUIVO_DADOS = "dados_apostas.json"

COR_PADRAO  = 0x2F3136
COR_SUCESSO = 0x2ECC71
COR_ERRO    = 0xE74C3C
COR_ALERTA  = 0xF1C40F
COR_INFO    = 0x3498DB

MODALIDADES = [
    ("1x1_mobile",    "1x1 Mobile",    "Mobile"),
    ("2x2_mobile",    "2x2 Mobile",    "Mobile"),
    ("3x3_mobile",    "3x3 Mobile",    "Mobile"),
    ("4x4_mobile",    "4x4 Mobile",    "Mobile"),
    ("1x1_emulador",  "1x1 Emulador",  "Emulador"),
    ("2x2_emulador",  "2x2 Emulador",  "Emulador"),
    ("3x3_emulador",  "3x3 Emulador",  "Emulador"),
    ("4x4_emulador",  "4x4 Emulador",  "Emulador"),
    ("1x1_mobilador", "1x1 Mobilador", "Mobilador"),
    ("2x2_mobilador", "2x2 Mobilador", "Mobilador"),
    ("3x3_mobilador", "3x3 Mobilador", "Mobilador"),
    ("4x4_mobilador", "4x4 Mobilador", "Mobilador"),
    ("2x2_misto",     "2x2 Misto",     "Misto"),
    ("3x3_misto",     "3x3 Misto",     "Misto"),
    ("4x4_misto",     "4x4 Misto",     "Misto"),
    ("1x1_tatico",    "1x1 Tático",    "Tático"),
    ("2x2_tatico",    "2x2 Tático",    "Tático"),
    ("3x3_tatico",    "3x3 Tático",    "Tático"),
    ("4x4_tatico",    "4x4 Tático",    "Tático"),
    ("1x1_full_soco", "1x1 Full Soco", "Full Soco"),
    ("2x2_full_soco", "2x2 Full Soco", "Full Soco"),
    ("3x3_full_soco", "3x3 Full Soco", "Full Soco"),
    ("4x4_full_soco", "4x4 Full Soco", "Full Soco"),
]

BOTOES_FILA_DISPONIVEIS = {
    "entrar_na_fila": ("✅ Entrar na Fila",  discord.ButtonStyle.success),
    "sair_da_fila":   ("🚪 Sair da Fila",   discord.ButtonStyle.danger),
    "ump_xm8":        ("🔫 UMP e XM8",      discord.ButtonStyle.primary),
    "gel_normal":     ("🟢 Gel Normal",      discord.ButtonStyle.secondary),
    "gel_infinito":   ("♾️ Gel Infinito",    discord.ButtonStyle.secondary),
    "1_emu":          ("💻 1 Emu",           discord.ButtonStyle.secondary),
    "2_emu":          ("💻 2 Emu",           discord.ButtonStyle.secondary),
    "3_emu":          ("💻 3 Emu",           discord.ButtonStyle.secondary),
}

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
bot = commands.Bot(command_prefix=PREFIXO_BOT, intents=intents, help_command=None)

# ─────────────────── DADOS ───────────────────

def dados_padrao():
    return {
        "configuracoes": {
            "taxa_adm": 0.00,
            "cargo_mediador": None,
            "cargo_bot": None,
            "cargo_stats": None,
            "cargo_pix": None,
            "cargo_salas": None,
            "cargo_enviar_salas": None,
            "modalidade_imagem": None,
        },
        "modalidades": {},
        "filas_ativas": {},
        "partidas_ativas": {},
        "partidas": [],
        "usuarios": {},
        "fila_mediadores": [],
        "fila_mediadores_canal_id": None,
        "fila_mediadores_msg_id": None,
        "pix_mediadores": {},
        "analistas_config": {"canal_id": None, "cargo_id": None}
    }

def carregar_dados():
    if os.path.exists(ARQUIVO_DADOS):
        with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
            d = json.load(f)
        base = dados_padrao()
        for k, v in base.items():
            if k not in d:
                d[k] = v
        for campo, val in base["configuracoes"].items():
            if campo not in d["configuracoes"]:
                d["configuracoes"][campo] = val
        for campo in ["filas_ativas", "partidas_ativas", "modalidades"]:
            if campo not in d:
                d[campo] = {}
        return d
    return dados_padrao()

def salvar_dados(dados):
    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

def get_stats(dados, uid):
    uid = str(uid)
    if uid not in dados["usuarios"]:
        dados["usuarios"][uid] = {"vitorias": 0, "vitorias_wo": 0, "derrotas": 0, "total_partidas": 0}
    u = dados["usuarios"][uid]
    for campo in ["vitorias", "vitorias_wo", "derrotas", "total_partidas"]:
        if campo not in u:
            u[campo] = 0
    return u

def get_mod_cfg(dados, mod_id):
    if "modalidades" not in dados:
        dados["modalidades"] = {}
    if mod_id not in dados["modalidades"]:
        dados["modalidades"][mod_id] = {
            "canal_id": None, "precos": [], "imagem": None, "cor": None,
            "botoes": ["entrar_na_fila", "sair_da_fila"]
        }
    return dados["modalidades"][mod_id]

def nome_modalidade(mod_id):
    for mid, nome, _ in MODALIDADES:
        if mid == mod_id:
            return nome
    return mod_id

# ─────────────────── PERMISSÕES ───────────────────

def tem_permissao(interaction, dados):
    if interaction.user.guild_permissions.administrator:
        return True
    cid = dados["configuracoes"].get("cargo_bot")
    if cid:
        r = interaction.guild.get_role(cid)
        if r and r in interaction.user.roles:
            return True
    return False

def eh_mediador(interaction, dados):
    if interaction.user.guild_permissions.administrator:
        return True
    cid = dados["configuracoes"].get("cargo_mediador")
    if cid:
        r = interaction.guild.get_role(cid)
        if r and r in interaction.user.roles:
            return True
    return False

def pode_enviar_salas(interaction, dados):
    if interaction.user.guild_permissions.administrator:
        return True
    cid = dados["configuracoes"].get("cargo_enviar_salas")
    if cid:
        r = interaction.guild.get_role(cid)
        if r and r in interaction.user.roles:
            return True
    return False

# ─────────────────── SISTEMA DE FILAS (QUEUE) ───────────────────

def build_fila_embed_ativa(msg_id, dados):
    fila = dados.get("filas_ativas", {}).get(str(msg_id))
    if not fila:
        return discord.Embed(title="⚔️ Fila", color=COR_INFO)

    mod_id = fila["mod_id"]
    preco = fila["preco"]
    nome = nome_modalidade(mod_id)
    cfg = get_mod_cfg(dados, mod_id)
    taxa_adm = dados.get("configuracoes", {}).get("taxa_adm", 0.00)
    modo = mod_id.split("_")[0].upper()

    cor_hex = cfg.get("cor")
    try:
        cor = int(cor_hex.lstrip("#"), 16) if cor_hex else COR_INFO
    except Exception:
        cor = COR_INFO

    embed = discord.Embed(title=f"⚔️ {nome}", color=cor)
    embed.add_field(name="💰 Preço", value=f"R${preco:.2f}", inline=True)
    embed.add_field(name="💸 Taxa",  value=f"R${taxa_adm:.2f}", inline=True)
    embed.add_field(name="🎮 Modo",  value=modo, inline=True)

    jogadores = fila.get("jogadores", {})
    linhas = []
    for bid, players in jogadores.items():
        if players:
            label = BOTOES_FILA_DISPONIVEIS.get(bid, (bid,))[0]
            for uid in players:
                linhas.append(f"<@{uid}> — {label}")

    embed.add_field(
        name="👥 Na Fila",
        value="\n".join(linhas) if linhas else "Nenhum jogador aguardando",
        inline=False
    )

    imagem = cfg.get("imagem")
    if imagem:
        try:
            embed.set_thumbnail(url=imagem)
        except Exception:
            pass
    return embed

def create_fila_view(msg_id, botoes_ids):
    view = View(timeout=None)
    for bid in botoes_ids:
        if bid not in BOTOES_FILA_DISPONIVEIS:
            continue
        label, style = BOTOES_FILA_DISPONIVEIS[bid]
        btn = Button(label=label, style=style, custom_id=f"fq:{msg_id}:{bid}")
        view.add_item(btn)
    return view

async def handle_fila_button(interaction: discord.Interaction):
    cid = interaction.data.get("custom_id", "")
    rest = cid[3:]
    colon = rest.index(":")
    msg_id = rest[:colon]
    bid    = rest[colon+1:]

    dados = carregar_dados()
    uid   = interaction.user.id
    fila  = dados.get("filas_ativas", {}).get(msg_id)

    if not fila:
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Fila não encontrada", color=COR_ERRO), ephemeral=True)
        return

    jogadores = fila.setdefault("jogadores", {})
    canal_id  = fila.get("canal_id")
    canal     = interaction.guild.get_channel(canal_id) if canal_id else interaction.channel

    async def atualizar_embed():
        try:
            msg = await canal.fetch_message(int(msg_id))
            await msg.edit(embed=build_fila_embed_ativa(msg_id, dados))
        except Exception:
            pass

    if bid == "sair_da_fila":
        removed = False
        for b in list(jogadores.keys()):
            if uid in jogadores[b]:
                jogadores[b].remove(uid)
                removed = True
        salvar_dados(dados)
        await atualizar_embed()
        await interaction.response.send_message(
            embed=discord.Embed(
                title="🚪 Saiu da fila" if removed else "❌ Você não está na fila",
                color=COR_ALERTA if removed else COR_ERRO
            ), ephemeral=True)
        return

    # Check already in queue
    for b, players in jogadores.items():
        if uid in players:
            await interaction.response.send_message(
                embed=discord.Embed(
                    title="❌ Você já está na fila!",
                    description="Clique em 🚪 Sair da Fila primeiro.",
                    color=COR_ERRO
                ), ephemeral=True)
            return

    jogadores.setdefault(bid, [])
    jogadores[bid].append(uid)
    salvar_dados(dados)

    label = BOTOES_FILA_DISPONIVEIS.get(bid, (bid,))[0]
    await interaction.response.send_message(
        embed=discord.Embed(
            title="✅ Entrou na fila!",
            description=f"Aguardando em: **{label}**",
            color=COR_SUCESSO
        ), ephemeral=True)

    await atualizar_embed()

    if len(jogadores[bid]) >= 2:
        j1 = jogadores[bid][0]
        j2 = jogadores[bid][1]
        jogadores[bid] = jogadores[bid][2:]
        salvar_dados(dados)
        await atualizar_embed()
        asyncio.create_task(create_match(interaction.guild, canal, j1, j2, fila, dados, bid))

# ─────────────────── CRIAÇÃO DE PARTIDA ───────────────────

async def create_match(guild, canal, j1_id, j2_id, fila, dados, bid):
    dados = carregar_dados()
    mod_id = fila["mod_id"]
    preco  = fila["preco"]
    nome   = nome_modalidade(mod_id)

    mediador_id = None
    if dados.get("fila_mediadores"):
        mediador_id = dados["fila_mediadores"].pop(0)
        salvar_dados(dados)
        await update_fila_mediador_embed(guild, dados)

    try:
        thread = await canal.create_thread(
            name=f"Partida • {nome} R${preco:.2f}",
            type=discord.ChannelType.private_thread,
            auto_archive_duration=1440
        )
    except Exception:
        try:
            thread = await canal.create_thread(
                name=f"Partida • {nome} R${preco:.2f}",
                auto_archive_duration=1440
            )
        except Exception:
            return

    j1 = guild.get_member(j1_id)
    j2 = guild.get_member(j2_id)
    med = guild.get_member(mediador_id) if mediador_id else None

    for m in [j1, j2, med]:
        if m:
            try:
                await thread.add_user(m)
            except Exception:
                pass

    thread_id = str(thread.id)
    dados = carregar_dados()
    dados.setdefault("partidas_ativas", {})[thread_id] = {
        "jogador1_id": j1_id,
        "jogador2_id": j2_id,
        "mediador_id": mediador_id,
        "mod_id": mod_id,
        "preco": preco,
        "bid": bid,
        "confirmacoes": [],
        "cancelado": False,
        "vencedor": None,
        "message_id": None
    }
    salvar_dados(dados)

    mentions = " ".join([m.mention for m in [j1, j2, med] if m])
    embed = build_partida_embed(thread_id, dados)
    view = create_partida_view(thread_id)
    msg = await thread.send(content=mentions, embed=embed, view=view)

    dados = carregar_dados()
    if thread_id in dados.get("partidas_ativas", {}):
        dados["partidas_ativas"][thread_id]["message_id"] = msg.id
        salvar_dados(dados)

    if med:
        try:
            await med.send(
                embed=discord.Embed(
                    title="🎮 Nova Partida!",
                    description=f"Você foi designado como mediador.\n**{nome}** — R${preco:.2f}\nTópico: {thread.mention}",
                    color=COR_INFO
                )
            )
        except Exception:
            pass

def build_partida_embed(thread_id, dados):
    p = dados.get("partidas_ativas", {}).get(str(thread_id), {})
    j1_id  = p.get("jogador1_id")
    j2_id  = p.get("jogador2_id")
    med_id = p.get("mediador_id")
    preco  = p.get("preco", 0)
    mod_id = p.get("mod_id", "")
    confs  = p.get("confirmacoes", [])

    embed = discord.Embed(
        title=f"⚔️ Partida — {nome_modalidade(mod_id)}",
        description=f"Valor: **R${preco:.2f}**",
        color=COR_INFO
    )
    embed.add_field(name="🧑 Jogador 1", value=f"<@{j1_id}> {'✅' if j1_id in confs else '⏳'}", inline=True)
    embed.add_field(name="🧑 Jogador 2", value=f"<@{j2_id}> {'✅' if j2_id in confs else '⏳'}", inline=True)
    if med_id:
        embed.add_field(name="⚖️ Mediador",  value=f"<@{med_id}>", inline=True)
    else:
        embed.add_field(name="⚖️ Mediador",  value="⚠️ Sem mediador", inline=True)

    vencedor = p.get("vencedor")
    if vencedor:
        embed.add_field(name="🏆 Vencedor", value=f"<@{vencedor}>", inline=False)

    return embed

def create_partida_view(thread_id):
    view = View(timeout=None)
    view.add_item(Button(label="✅ Confirmar",       style=discord.ButtonStyle.success,   custom_id=f"pm:{thread_id}:confirmar"))
    view.add_item(Button(label="❌ Cancelar",         style=discord.ButtonStyle.danger,    custom_id=f"pm:{thread_id}:cancelar"))
    view.add_item(Button(label="🏆 Definir Vencedor", style=discord.ButtonStyle.secondary, custom_id=f"pm:{thread_id}:vencedor"))
    return view

async def handle_partida_button(interaction: discord.Interaction):
    cid = interaction.data.get("custom_id", "")
    rest = cid[3:]
    colon = rest.rindex(":")
    thread_id = rest[:colon]
    action    = rest[colon+1:]

    dados = carregar_dados()
    p = dados.get("partidas_ativas", {}).get(thread_id)

    if not p:
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Partida não encontrada", color=COR_ERRO), ephemeral=True)
        return

    uid = interaction.user.id
    j1_id  = p["jogador1_id"]
    j2_id  = p["jogador2_id"]
    med_id = p.get("mediador_id")
    is_player   = uid in [j1_id, j2_id]
    is_mediador = uid == med_id or interaction.user.guild_permissions.administrator

    if action == "confirmar":
        if not is_player:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Apenas os jogadores podem confirmar", color=COR_ERRO), ephemeral=True)
            return
        if uid in p["confirmacoes"]:
            await interaction.response.send_message(
                embed=discord.Embed(title="⚠️ Você já confirmou", color=COR_ALERTA), ephemeral=True)
            return
        if p.get("cancelado"):
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Partida cancelada", color=COR_ERRO), ephemeral=True)
            return

        p["confirmacoes"].append(uid)
        salvar_dados(dados)

        await interaction.response.send_message(
            embed=discord.Embed(
                title="✅ Confirmado!",
                description=f"<@{uid}> confirmou a partida.",
                color=COR_SUCESSO
            )
        )

        # Atualizar embed
        try:
            msg = await interaction.channel.fetch_message(p["message_id"])
            await msg.edit(embed=build_partida_embed(thread_id, dados))
        except Exception:
            pass

        # Ambos confirmaram → enviar PIX
        if j1_id in p["confirmacoes"] and j2_id in p["confirmacoes"]:
            pix = dados.get("pix_mediadores", {}).get(str(med_id))
            if pix:
                embed_pix = discord.Embed(
                    title="💳 PIX do Mediador",
                    description="Partida confirmada! Envie o pagamento:",
                    color=COR_SUCESSO
                )
                embed_pix.add_field(name="👤 Nome",  value=pix.get("nome", "—"), inline=True)
                embed_pix.add_field(name="🏦 Banco", value=pix.get("banco", "—"), inline=True)
                embed_pix.add_field(name="🔑 Chave PIX", value=f"`{pix.get('chave', '—')}`", inline=False)
                await interaction.channel.send(embed=embed_pix)
            else:
                await interaction.channel.send(
                    embed=discord.Embed(
                        title="✅ Ambos confirmaram!",
                        description="⚠️ O mediador ainda não configurou o PIX.",
                        color=COR_ALERTA
                    )
                )

    elif action == "cancelar":
        if p.get("cancelado"):
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Já cancelada", color=COR_ERRO), ephemeral=True)
            return

        ambos_confirmaram = j1_id in p["confirmacoes"] and j2_id in p["confirmacoes"]
        if ambos_confirmaram and not is_mediador:
            await interaction.response.send_message(
                embed=discord.Embed(
                    title="❌ Não é possível cancelar",
                    description="Ambos os jogadores já confirmaram. Apenas o mediador pode cancelar.",
                    color=COR_ERRO
                ), ephemeral=True)
            return

        if not is_player and not is_mediador:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Sem permissão para cancelar", color=COR_ERRO), ephemeral=True)
            return

        p["cancelado"] = True
        salvar_dados(dados)

        await interaction.response.send_message(
            embed=discord.Embed(
                title="❌ Partida Cancelada",
                description=f"Cancelada por <@{uid}>. O tópico será deletado em **10 segundos**.",
                color=COR_ERRO
            )
        )
        await asyncio.sleep(10)
        try:
            await interaction.channel.delete()
        except Exception:
            pass
        dados = carregar_dados()
        dados.get("partidas_ativas", {}).pop(thread_id, None)
        salvar_dados(dados)

    elif action == "vencedor":
        if not is_mediador and not (is_player and not p.get("vencedor")):
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Apenas o mediador pode definir o vencedor", color=COR_ERRO), ephemeral=True)
            return
        if not is_mediador:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Apenas o mediador pode definir o vencedor", color=COR_ERRO), ephemeral=True)
            return

        view = EscolherTipoVitoriaView(thread_id, j1_id, j2_id)
        await interaction.response.send_message(
            embed=discord.Embed(title="🏆 Tipo de Vitória", description="Escolha o tipo:", color=COR_INFO),
            view=view, ephemeral=True
        )

class EscolherTipoVitoriaView(View):
    def __init__(self, thread_id, j1_id, j2_id):
        super().__init__(timeout=120)
        self.thread_id = thread_id
        self.j1_id = j1_id
        self.j2_id = j2_id

        b1 = Button(label="🏆 Vitória", style=discord.ButtonStyle.success)
        b1.callback = self.vitoria
        self.add_item(b1)

        b2 = Button(label="🤝 Vitória por W.O", style=discord.ButtonStyle.secondary)
        b2.callback = self.vitoria_wo
        self.add_item(b2)

    async def _escolher_jogador(self, interaction, tipo_wo):
        view = EscolherVencedorView(self.thread_id, self.j1_id, self.j2_id, tipo_wo)
        await interaction.response.edit_message(
            embed=discord.Embed(title="🏆 Escolha o Vencedor", description="Quem ganhou?", color=COR_INFO),
            view=view
        )

    async def vitoria(self, interaction):
        await self._escolher_jogador(interaction, False)

    async def vitoria_wo(self, interaction):
        await self._escolher_jogador(interaction, True)

class EscolherVencedorView(View):
    def __init__(self, thread_id, j1_id, j2_id, tipo_wo):
        super().__init__(timeout=120)
        self.thread_id = thread_id
        self.tipo_wo   = tipo_wo

        b1 = Button(label=f"Jogador 1 (<@{j1_id}>)", style=discord.ButtonStyle.primary)
        b1.callback = self._make_cb(j1_id, j2_id)
        self.add_item(b1)

        b2 = Button(label=f"Jogador 2 (<@{j2_id}>)", style=discord.ButtonStyle.primary)
        b2.callback = self._make_cb(j2_id, j1_id)
        self.add_item(b2)

    def _make_cb(self, vencedor_id, perdedor_id):
        tipo_wo    = self.tipo_wo
        thread_id  = self.thread_id

        async def cb(interaction):
            dados = carregar_dados()
            p = dados.get("partidas_ativas", {}).get(thread_id)
            if p:
                p["vencedor"] = vencedor_id

            stats_v = get_stats(dados, vencedor_id)
            stats_p = get_stats(dados, perdedor_id)

            if tipo_wo:
                stats_v["vitorias_wo"] += 1
            else:
                stats_v["vitorias"] += 1
            stats_v["total_partidas"] += 1
            stats_p["derrotas"] += 1
            stats_p["total_partidas"] += 1

            salvar_dados(dados)

            tipo_str = "W.O" if tipo_wo else "Normal"
            await interaction.response.edit_message(
                embed=discord.Embed(
                    title="🏆 Vencedor Definido!",
                    description=f"<@{vencedor_id}> venceu por **{tipo_str}**!\n+1 estatística registrada.",
                    color=COR_SUCESSO
                ), view=None
            )
            try:
                msg = await interaction.channel.fetch_message(p["message_id"])
                await msg.edit(embed=build_partida_embed(thread_id, dados))
            except Exception:
                pass

        return cb

# ─────────────────── FILA MEDIADORES ───────────────────

async def update_fila_mediador_embed(guild, dados):
    canal_id = dados.get("fila_mediadores_canal_id")
    msg_id   = dados.get("fila_mediadores_msg_id")
    if not canal_id or not msg_id:
        return
    canal = guild.get_channel(canal_id)
    if not canal:
        return
    try:
        msg = await canal.fetch_message(msg_id)
        await msg.edit(embed=build_fila_mediador_embed(dados))
    except Exception:
        pass

def build_fila_mediador_embed(dados):
    fila = dados.get("fila_mediadores", [])
    embed = discord.Embed(title="⚖️ Fila de Mediadores", color=COR_INFO)
    if fila:
        linhas = [f"**{i+1}.** <@{uid}>" for i, uid in enumerate(fila[:10])]
        embed.description = "\n".join(linhas)
    else:
        embed.description = "Nenhum mediador na fila."
    embed.set_footer(text=f"Total: {len(fila[:10])}/10 mediadores")
    return embed

class FilaMediadorView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Entrar", style=discord.ButtonStyle.success,   custom_id="fm:entrar")
    async def entrar(self, interaction: discord.Interaction, button):
        dados = carregar_dados()
        uid   = interaction.user.id

        cargo_id = dados["configuracoes"].get("cargo_mediador")
        if cargo_id:
            cargo = interaction.guild.get_role(cargo_id)
            if cargo and cargo not in interaction.user.roles:
                await interaction.response.send_message(
                    embed=discord.Embed(title="❌ Sem permissão", description="Você não tem o cargo de mediador.", color=COR_ERRO),
                    ephemeral=True)
                return

        fila = dados.setdefault("fila_mediadores", [])
        if uid in fila:
            await interaction.response.send_message(
                embed=discord.Embed(title="⚠️ Você já está na fila", color=COR_ALERTA), ephemeral=True)
            return
        if len(fila) >= 10:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Fila cheia (máx. 10)", color=COR_ERRO), ephemeral=True)
            return

        fila.append(uid)
        dados["fila_mediadores_canal_id"] = interaction.channel.id
        dados["fila_mediadores_msg_id"]   = interaction.message.id
        salvar_dados(dados)
        await update_fila_mediador_embed(interaction.guild, dados)
        await interaction.response.send_message(
            embed=discord.Embed(title="✅ Entrou na fila!", description=f"Posição: **#{len(fila)}**", color=COR_SUCESSO),
            ephemeral=True)

    @discord.ui.button(label="🚪 Sair", style=discord.ButtonStyle.danger, custom_id="fm:sair")
    async def sair(self, interaction: discord.Interaction, button):
        dados = carregar_dados()
        uid   = interaction.user.id
        fila  = dados.get("fila_mediadores", [])
        if uid not in fila:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Você não está na fila", color=COR_ERRO), ephemeral=True)
            return
        fila.remove(uid)
        salvar_dados(dados)
        await update_fila_mediador_embed(interaction.guild, dados)
        await interaction.response.send_message(
            embed=discord.Embed(title="🚪 Saiu da fila", color=COR_ALERTA), ephemeral=True)

    @discord.ui.button(label="💳 Configurar PIX", style=discord.ButtonStyle.primary, custom_id="fm:config_pix")
    async def config_pix(self, interaction: discord.Interaction, button):
        await interaction.response.send_modal(ModalConfigurarPIX())

    @discord.ui.button(label="👁️ Ver meu PIX", style=discord.ButtonStyle.secondary, custom_id="fm:view_pix")
    async def view_pix(self, interaction: discord.Interaction, button):
        dados = carregar_dados()
        uid = str(interaction.user.id)
        pix = dados.get("pix_mediadores", {}).get(uid)
        if not pix:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Nenhum PIX cadastrado", description="Clique em **Configurar PIX** para cadastrar.", color=COR_ERRO),
                ephemeral=True)
            return
        embed = discord.Embed(title="💳 Seu PIX", color=COR_INFO)
        embed.add_field(name="👤 Nome",  value=pix.get("nome", "—"), inline=True)
        embed.add_field(name="🏦 Banco", value=pix.get("banco", "—"), inline=True)
        embed.add_field(name="🔑 Chave", value=f"`{pix.get('chave', '—')}`", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="🔄 Resetar Fila", style=discord.ButtonStyle.danger, custom_id="fm:resetar")
    async def resetar(self, interaction: discord.Interaction, button):
        dados = carregar_dados()
        if not tem_permissao(interaction, dados):
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Sem permissão", color=COR_ERRO), ephemeral=True)
            return
        dados["fila_mediadores"] = []
        salvar_dados(dados)
        await update_fila_mediador_embed(interaction.guild, dados)
        await interaction.response.send_message(
            embed=discord.Embed(title="✅ Fila resetada!", color=COR_SUCESSO), ephemeral=True)

class ModalConfigurarPIX(Modal):
    def __init__(self):
        super().__init__(title="Configurar PIX", timeout=None)
        self.add_item(TextInput(label="Nome Completo", required=True, max_length=100))
        self.add_item(TextInput(label="Banco",         required=True, max_length=50))
        self.add_item(TextInput(label="Chave PIX",     required=True, max_length=150))

    async def on_submit(self, interaction):
        dados = carregar_dados()
        uid = str(interaction.user.id)
        dados.setdefault("pix_mediadores", {})[uid] = {
            "nome":  self.children[0].value,
            "banco": self.children[1].value,
            "chave": self.children[2].value
        }
        salvar_dados(dados)
        await interaction.response.send_message(
            embed=discord.Embed(title="✅ PIX Configurado", color=COR_SUCESSO), ephemeral=True)

# ─────────────────── PAINEL CONFIG ───────────────────

class PainelView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="⚙️ Configurações do Bot", style=discord.ButtonStyle.primary, custom_id="painel:config")
    async def config(self, interaction: discord.Interaction, button):
        embed = discord.Embed(title="⚙️ Configurações do Bot", color=COR_INFO)
        embed.description = "Configure os parâmetros do bot abaixo."
        view = ConfigView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class ConfigView(View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _sel_cargo(self, interaction, campo, titulo):
        cargos = [r for r in interaction.guild.roles if not r.managed and r != interaction.guild.default_role][:25]
        if not cargos:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Nenhum cargo disponível", color=COR_ERRO), ephemeral=True)
            return
        opcoes = [discord.SelectOption(label=r.name[:25], value=str(r.id)) for r in cargos]
        campo_local = campo

        class V(View):
            def __init__(self_v):
                super().__init__(timeout=120)
                s = Select(placeholder=f"Cargo: {titulo}", options=opcoes)
                async def cb(inter):
                    dados = carregar_dados()
                    dados["configuracoes"][campo_local] = int(inter.data["values"][0])
                    salvar_dados(dados)
                    cargo = inter.guild.get_role(int(inter.data["values"][0]))
                    await inter.response.send_message(
                        embed=discord.Embed(title=f"✅ {titulo} Definido", description=cargo.mention if cargo else "—", color=COR_SUCESSO),
                        ephemeral=True)
                s.callback = cb
                self_v.add_item(s)

        await interaction.response.send_message(
            embed=discord.Embed(title=f"⚙️ Selecionar: {titulo}", color=COR_INFO),
            view=V(), ephemeral=True)

    @discord.ui.button(label="💰 Taxa ADM", style=discord.ButtonStyle.primary, row=0)
    async def taxa_adm(self, interaction: discord.Interaction, button):
        await interaction.response.send_modal(ModalTaxaAdm())

    @discord.ui.button(label="⚖️ Cargo Mediador", style=discord.ButtonStyle.secondary, row=0)
    async def cargo_mediador(self, interaction: discord.Interaction, button):
        await self._sel_cargo(interaction, "cargo_mediador", "Cargo Mediador")

    @discord.ui.button(label="🤖 Cargo Bot (slash)", style=discord.ButtonStyle.secondary, row=0)
    async def cargo_bot(self, interaction: discord.Interaction, button):
        await self._sel_cargo(interaction, "cargo_bot", "Cargo Bot (slash)")

    @discord.ui.button(label="🏠 Cargo Enviar Salas", style=discord.ButtonStyle.secondary, row=1)
    async def cargo_salas(self, interaction: discord.Interaction, button):
        await self._sel_cargo(interaction, "cargo_enviar_salas", "Cargo Enviar Salas")

class ModalTaxaAdm(Modal):
    def __init__(self):
        super().__init__(title="Definir Taxa de Administração", timeout=None)
        self.add_item(TextInput(label="Taxa (ex: 0.15, 0.50, 1.00)", placeholder="Valor decimal", required=True, max_length=10))

    async def on_submit(self, interaction):
        try:
            valor = float(self.children[0].value.replace(",", "."))
            if valor < 0:
                raise ValueError
            dados = carregar_dados()
            dados["configuracoes"]["taxa_adm"] = valor
            salvar_dados(dados)
            await interaction.response.send_message(
                embed=discord.Embed(title="✅ Taxa Definida", description=f"Taxa: **R${valor:.2f}**", color=COR_SUCESSO),
                ephemeral=True)
        except ValueError:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Valor Inválido", color=COR_ERRO), ephemeral=True)

# ─────────────────── /CLEAR ───────────────────

class ClearChannelSelectView(View):
    def __init__(self, clear_view, orig_interaction):
        super().__init__(timeout=120)
        self.clear_view = clear_view
        self.orig_interaction = orig_interaction

        s = discord.ui.ChannelSelect(
            placeholder="Selecione os canais para limpar...",
            min_values=1,
            max_values=25,
            channel_types=[discord.ChannelType.text]
        )

        async def cb(inter: discord.Interaction):
            ids = [int(v) for v in inter.data["values"]]
            for i in ids:
                if i not in clear_view.canais_selecionados and len(clear_view.canais_selecionados) < 30:
                    clear_view.canais_selecionados.append(i)
            nomes = " ".join([f"<#{v}>" for v in clear_view.canais_selecionados])
            embed_upd = discord.Embed(title="🧹 Painel de Limpeza", color=COR_INFO)
            embed_upd.add_field(
                name=f"📌 Canais selecionados ({len(clear_view.canais_selecionados)}/30)",
                value=nomes or "Nenhum",
                inline=False
            )
            embed_upd.set_footer(text="Clique em ✅ Confirmar para apagar as mensagens.")
            try:
                await orig_interaction.edit_original_response(embed=embed_upd, view=clear_view)
            except Exception:
                pass
            await inter.response.send_message(
                embed=discord.Embed(
                    title=f"✅ {len(ids)} canal(is) adicionado(s)",
                    description=f"Total selecionado: {len(clear_view.canais_selecionados)}/30",
                    color=COR_SUCESSO
                ), ephemeral=True)

        s.callback = cb
        self.add_item(s)

class ModalClearQuantidade(Modal):
    def __init__(self, canais_ids):
        super().__init__(title="Quantidade de Mensagens", timeout=None)
        self.canais_ids = canais_ids
        self.add_item(TextInput(label="Quantidade (1 a 500)", placeholder="Ex: 100", required=True, max_length=3))

    async def on_submit(self, interaction):
        try:
            qtd = int(self.children[0].value.strip())
            if not 1 <= qtd <= 500:
                raise ValueError
            if not self.canais_ids:
                await interaction.response.send_message(
                    embed=discord.Embed(title="❌ Nenhum canal selecionado", color=COR_ERRO), ephemeral=True)
                return
            await interaction.response.defer(ephemeral=True)
            total, erros = 0, []
            for cid in self.canais_ids:
                canal = interaction.guild.get_channel(cid)
                if canal:
                    try:
                        deleted = await canal.purge(limit=qtd)
                        total += len(deleted)
                    except discord.Forbidden:
                        erros.append(canal.name)
                    except Exception as e:
                        erros.append(f"{canal.name} ({e})")
            desc = f"**{total}** mensagem(s) apagada(s) em **{len(self.canais_ids)}** canal(is)."
            if erros:
                desc += f"\n⚠️ Sem permissão em: {', '.join(erros)}"
            await interaction.followup.send(
                embed=discord.Embed(title="✅ Limpeza Concluída", description=desc, color=COR_SUCESSO), ephemeral=True)
        except ValueError:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Quantidade inválida (1-500)", color=COR_ERRO), ephemeral=True)

class ClearView(View):
    def __init__(self, original_interaction):
        super().__init__(timeout=None)
        self.canais_selecionados = []
        self.original_interaction = original_interaction

    @discord.ui.button(label="📋 Selecionar Canais", style=discord.ButtonStyle.primary, custom_id="clear:buscar", row=0)
    async def buscar(self, interaction: discord.Interaction, button):
        await interaction.response.send_message(
            embed=discord.Embed(
                title="📋 Selecionar Canais",
                description="Escolha os canais abaixo. Pode digitar para filtrar.",
                color=COR_INFO
            ),
            view=ClearChannelSelectView(self, self.original_interaction),
            ephemeral=True
        )

    @discord.ui.button(label="✅ Confirmar", style=discord.ButtonStyle.success, custom_id="clear:confirmar", row=0)
    async def confirmar(self, interaction: discord.Interaction, button):
        if not self.canais_selecionados:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Nenhum canal selecionado", color=COR_ERRO), ephemeral=True)
            return
        await interaction.response.send_modal(ModalClearQuantidade(self.canais_selecionados))

# ─────────────────── /CRIAR_FILAS ───────────────────

def build_painel_principal_embed():
    return discord.Embed(
        title="⚙️ Gerenciador de Filas",
        description="**📤 Enviar Filas** → Envia as filas para os canais configurados.\n**✏️ Editar Filas** → Configure modalidades, preços, botões e canais.",
        color=COR_INFO
    )

def build_editar_filas_embed(guild, dados):
    categorias = {}
    for mod_id, nome, cat in MODALIDADES:
        categorias.setdefault(cat, []).append((mod_id, nome))
    embed = discord.Embed(title="📋 Modalidades", color=COR_INFO)
    for cat, mods in categorias.items():
        linhas = []
        for mod_id, nome in mods:
            cfg = get_mod_cfg(dados, mod_id)
            cid = cfg.get("canal_id")
            if cid:
                canal = guild.get_channel(cid)
                status = f"<#{cid}>" if canal else "Canal não encontrado ❌"
                icon = "🟢"
            else:
                status = "Nenhum canal definido ❌"
                icon = "🔴"
            linhas.append(f"{icon} **{nome}**: {status}")
        embed.add_field(name=f"Modalidades {cat}:", value="\n".join(linhas), inline=False)
    return embed

def build_editar_categoria_embed(mod_id, dados):
    cfg = get_mod_cfg(dados, mod_id)
    nome = nome_modalidade(mod_id)
    cor_hex = cfg.get("cor")
    try:
        cor = int(cor_hex.lstrip("#"), 16) if cor_hex else COR_INFO
    except Exception:
        cor = COR_INFO
    precos_str = ", ".join([f"R${p:.2f}" for p in cfg.get("precos", [])]) or "Nenhum"
    canal_str  = f"<#{cfg['canal_id']}>" if cfg.get("canal_id") else "Nenhum"
    bots_str   = ", ".join([BOTOES_FILA_DISPONIVEIS[b][0] for b in cfg.get("botoes", []) if b in BOTOES_FILA_DISPONIVEIS]) or "Padrão"
    embed = discord.Embed(title=f"✏️ Editando: {nome}", color=cor)
    embed.add_field(name="💰 Preços",  value=precos_str, inline=False)
    embed.add_field(name="📺 Canal",   value=canal_str,  inline=True)
    embed.add_field(name="🎮 Botões",  value=bots_str,   inline=False)
    if cor_hex:
        embed.add_field(name="🎨 Cor", value=f"`{cor_hex}`", inline=True)
    if cfg.get("imagem"):
        try:
            embed.set_thumbnail(url=cfg["imagem"])
        except Exception:
            pass
    return embed

class ModalDefinirPreco(Modal):
    def __init__(self, mod_id, edit_view):
        super().__init__(title=f"Preços — {nome_modalidade(mod_id)}", timeout=None)
        self.mod_id = mod_id
        self.edit_view = edit_view
        self.add_item(TextInput(
            label="Preços separados por vírgula (até 300)",
            placeholder="Ex: 1.00, 2.00, 5.00",
            required=True, style=discord.TextStyle.paragraph, max_length=4000
        ))

    async def on_submit(self, interaction):
        raw = self.children[0].value.replace(" ", "")
        precos = []
        try:
            for p in [x for x in raw.split(",") if x]:
                v = float(p.replace(",", "."))
                if v <= 0:
                    raise ValueError
                precos.append(round(v, 2))
            if not precos:
                raise ValueError
        except ValueError:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Valores inválidos", color=COR_ERRO), ephemeral=True)
            return
        dados = carregar_dados()
        get_mod_cfg(dados, self.mod_id)["precos"] = precos
        salvar_dados(dados)
        lista = ", ".join([f"R${p:.2f}" for p in precos])
        await interaction.response.send_message(
            embed=discord.Embed(title="✅ Preços Definidos", description=f"**{len(precos)}** preço(s): {lista}", color=COR_SUCESSO),
            ephemeral=True)
        try:
            await self.edit_view.original_interaction.edit_original_response(
                embed=build_editar_categoria_embed(self.mod_id, dados), view=self.edit_view)
        except Exception:
            pass

class ModalModalidadesConfig(Modal):
    def __init__(self, mod_id, edit_view):
        super().__init__(title=f"Modalidade — {nome_modalidade(mod_id)}", timeout=None)
        self.mod_id = mod_id
        self.edit_view = edit_view
        dados = carregar_dados()
        cfg = get_mod_cfg(dados, mod_id)
        self.add_item(TextInput(label="URL da imagem (thumbnail)", placeholder="https://...", required=False, default=cfg.get("imagem") or ""))
        self.add_item(TextInput(label="Cor da borda (hex) ex: #2ECC71", placeholder="#2ECC71", required=False, max_length=10, default=cfg.get("cor") or ""))

    async def on_submit(self, interaction):
        url = self.children[0].value.strip() or None
        cor = self.children[1].value.strip() or None
        if cor and not cor.startswith("#"):
            cor = "#" + cor
        if cor:
            try:
                int(cor.lstrip("#"), 16)
            except ValueError:
                await interaction.response.send_message(
                    embed=discord.Embed(title="❌ Cor inválida", description="Use formato hex: #2ECC71", color=COR_ERRO), ephemeral=True)
                return
        dados = carregar_dados()
        cfg = get_mod_cfg(dados, self.mod_id)
        if url is not None:
            cfg["imagem"] = url
        if cor is not None:
            cfg["cor"] = cor
        salvar_dados(dados)
        embed_resp = discord.Embed(title="✅ Modalidade Atualizada", color=COR_SUCESSO)
        if url:
            try:
                embed_resp.set_thumbnail(url=url)
            except Exception:
                pass
        await interaction.response.send_message(embed=embed_resp, ephemeral=True)
        try:
            await self.edit_view.original_interaction.edit_original_response(
                embed=build_editar_categoria_embed(self.mod_id, dados), view=self.edit_view)
        except Exception:
            pass

class SelecionarBotoesView(View):
    def __init__(self, mod_id, edit_view):
        super().__init__(timeout=120)
        self.mod_id = mod_id
        self.edit_view = edit_view
        dados = carregar_dados()
        selecionados = get_mod_cfg(dados, mod_id).get("botoes", [])
        opcoes = [
            discord.SelectOption(label=label, value=key, default=(key in selecionados))
            for key, (label, _) in BOTOES_FILA_DISPONIVEIS.items()
        ]
        s = Select(placeholder="Selecione os botões (mínimo 2)...", options=opcoes, min_values=2, max_values=len(opcoes))
        async def cb(inter):
            escolhidos = inter.data["values"]
            dados2 = carregar_dados()
            get_mod_cfg(dados2, mod_id)["botoes"] = escolhidos
            salvar_dados(dados2)
            nomes = ", ".join([BOTOES_FILA_DISPONIVEIS[b][0] for b in escolhidos if b in BOTOES_FILA_DISPONIVEIS])
            await inter.response.send_message(
                embed=discord.Embed(title="✅ Botões Definidos", description=nomes, color=COR_SUCESSO), ephemeral=True)
            try:
                await edit_view.original_interaction.edit_original_response(
                    embed=build_editar_categoria_embed(mod_id, dados2), view=edit_view)
            except Exception:
                pass
        s.callback = cb
        self.add_item(s)

class SelecionarCanalFilaView(View):
    def __init__(self, mod_id, edit_view, guild, original_interaction):
        super().__init__(timeout=120)
        self.mod_id = mod_id
        self.edit_view = edit_view

        s = discord.ui.ChannelSelect(
            placeholder="Selecione o canal da fila...",
            min_values=1,
            max_values=1,
            channel_types=[discord.ChannelType.text]
        )

        async def cb(inter: discord.Interaction):
            canal_id = int(inter.data["values"][0])
            dados = carregar_dados()
            get_mod_cfg(dados, mod_id)["canal_id"] = canal_id
            salvar_dados(dados)
            await inter.response.send_message(
                embed=discord.Embed(title="✅ Canal Definido", description=f"<#{canal_id}>", color=COR_SUCESSO),
                ephemeral=True
            )
            try:
                await edit_view.original_interaction.edit_original_response(
                    embed=build_editar_categoria_embed(mod_id, dados), view=edit_view)
            except Exception:
                pass

        s.callback = cb
        self.add_item(s)

class EditarCategoriaView(View):
    def __init__(self, mod_id, original_interaction, main_interaction):
        super().__init__(timeout=None)
        self.mod_id = mod_id
        self.original_interaction = original_interaction
        self.main_interaction = main_interaction

        b1 = Button(label="💰 Definir Preço",        style=discord.ButtonStyle.primary,   row=0)
        b2 = Button(label="🖼️ Modalidades",          style=discord.ButtonStyle.success,   row=0)
        b3 = Button(label="🎮 Modalidades de Botões", style=discord.ButtonStyle.primary,   row=0)
        b4 = Button(label="📺 Definir Canal",         style=discord.ButtonStyle.primary,   row=1)
        b5 = Button(label="◀️ Voltar",                style=discord.ButtonStyle.danger,    row=1)

        async def cb1(inter): await inter.response.send_modal(ModalDefinirPreco(mod_id, self))
        async def cb2(inter): await inter.response.send_modal(ModalModalidadesConfig(mod_id, self))
        async def cb3(inter):
            await inter.response.send_message(
                embed=discord.Embed(title=f"🎮 Botões — {nome_modalidade(mod_id)}", color=COR_INFO),
                view=SelecionarBotoesView(mod_id, self), ephemeral=True)
        async def cb4(inter):
            await inter.response.send_message(
                embed=discord.Embed(title=f"📺 Canal — {nome_modalidade(mod_id)}", color=COR_INFO),
                view=SelecionarCanalFilaView(mod_id, self, inter.guild, inter), ephemeral=True)
        async def cb5(inter):
            dados = carregar_dados()
            await inter.response.edit_message(
                embed=build_editar_filas_embed(inter.guild, dados),
                view=EditarFilasView(self.main_interaction))

        b1.callback, b2.callback, b3.callback, b4.callback, b5.callback = cb1, cb2, cb3, cb4, cb5
        for b in [b1, b2, b3, b4, b5]:
            self.add_item(b)

class EditarFilasView(View):
    def __init__(self, main_interaction):
        super().__init__(timeout=None)
        self.main_interaction = main_interaction
        opcoes = [
            discord.SelectOption(label=nome, value=mod_id, description=f"Categoria: {cat}")
            for mod_id, nome, cat in MODALIDADES
        ]
        s = Select(placeholder="Selecione uma modalidade para editar...", options=opcoes, row=0)
        async def cb_sel(inter):
            mid  = inter.data["values"][0]
            dados = carregar_dados()
            await inter.response.edit_message(
                embed=build_editar_categoria_embed(mid, dados),
                view=EditarCategoriaView(mid, inter, self.main_interaction))
        s.callback = cb_sel
        self.add_item(s)

        btn_voltar = Button(label="◀️ Voltar", style=discord.ButtonStyle.secondary, row=1)
        btn_enviar = Button(label="🚀 Criar ou Atualizar Filas", style=discord.ButtonStyle.success, row=1)

        async def cb_voltar(inter):
            await inter.response.edit_message(embed=build_painel_principal_embed(), view=FilaPrincipalView())
        async def cb_enviar(inter):
            await _enviar_filas(inter)

        btn_voltar.callback = cb_voltar
        btn_enviar.callback = cb_enviar
        self.add_item(btn_voltar)
        self.add_item(btn_enviar)

def build_fila_view_msg(msg_id, botoes_ids):
    view = View(timeout=None)
    for bid in botoes_ids:
        if bid not in BOTOES_FILA_DISPONIVEIS:
            continue
        label, style = BOTOES_FILA_DISPONIVEIS[bid]
        view.add_item(Button(label=label, style=style, custom_id=f"fq:{msg_id}:{bid}"))
    return view

async def _enviar_filas(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    dados    = carregar_dados()
    taxa_adm = dados.get("configuracoes", {}).get("taxa_adm", 0.00)
    enviadas, erros = 0, []

    for mod_id, nome, _ in MODALIDADES:
        cfg      = get_mod_cfg(dados, mod_id)
        canal_id = cfg.get("canal_id")
        precos   = cfg.get("precos", [])
        botoes   = cfg.get("botoes", ["entrar_na_fila", "sair_da_fila"])

        if not canal_id or not precos:
            continue
        canal = interaction.guild.get_channel(canal_id)
        if not canal:
            erros.append(f"{nome}: canal não encontrado")
            continue

        for preco in precos:
            try:
                cor_hex = cfg.get("cor")
                try:
                    cor = int(cor_hex.lstrip("#"), 16) if cor_hex else COR_INFO
                except Exception:
                    cor = COR_INFO

                modo  = mod_id.split("_")[0].upper()
                embed = discord.Embed(title=f"⚔️ {nome}", color=cor)
                embed.add_field(name="💰 Preço", value=f"R${preco:.2f}", inline=True)
                embed.add_field(name="💸 Taxa",  value=f"R${taxa_adm:.2f}", inline=True)
                embed.add_field(name="🎮 Modo",  value=modo, inline=True)
                embed.add_field(name="👥 Na Fila", value="Nenhum jogador aguardando", inline=False)
                if cfg.get("imagem"):
                    try:
                        embed.set_thumbnail(url=cfg["imagem"])
                    except Exception:
                        pass

                # Send first, then use message_id for buttons
                msg = await canal.send(embed=embed)
                msg_id = str(msg.id)

                # Store fila
                dados = carregar_dados()
                dados.setdefault("filas_ativas", {})[msg_id] = {
                    "mod_id": mod_id, "preco": preco,
                    "canal_id": canal_id, "jogadores": {}
                }
                salvar_dados(dados)

                # Edit with buttons now that we have message_id
                view = build_fila_view_msg(msg_id, botoes)
                await msg.edit(view=view)

                enviadas += 1
            except discord.Forbidden:
                erros.append(f"{nome} R${preco:.2f}: sem permissão")
            except Exception as e:
                erros.append(f"{nome} R${preco:.2f}: {e}")

    desc = f"✅ **{enviadas}** fila(s) enviada(s) com sucesso!"
    if erros:
        desc += "\n\n⚠️ Erros:\n" + "\n".join(erros[:10])
    if enviadas == 0 and not erros:
        desc = "⚠️ Configure canal e preço nas modalidades primeiro."

    await interaction.followup.send(
        embed=discord.Embed(title="📤 Resultado", description=desc, color=COR_SUCESSO if enviadas > 0 else COR_ALERTA),
        ephemeral=True)

class FilaPrincipalView(View):
    def __init__(self):
        super().__init__(timeout=None)
        b1 = Button(label="📤 Enviar Filas",  style=discord.ButtonStyle.success,   row=0)
        b2 = Button(label="✏️ Editar Filas",  style=discord.ButtonStyle.secondary, row=0)

        async def cb1(inter): await _enviar_filas(inter)
        async def cb2(inter):
            dados = carregar_dados()
            await inter.response.edit_message(
                embed=build_editar_filas_embed(inter.guild, dados),
                view=EditarFilasView(inter))

        b1.callback, b2.callback = cb1, cb2
        self.add_item(b1)
        self.add_item(b2)

# ─────────────────── /ENVIAR SALAS ───────────────────

class ModalEnviarSala(Modal):
    def __init__(self):
        super().__init__(title="Enviar Sala", timeout=None)
        self.add_item(TextInput(label="ID da Sala (até 20 números)", placeholder="Ex: 12345678901234567890", required=True, max_length=20))
        self.add_item(TextInput(label="Senha (até 2 caracteres)",    placeholder="Ex: 42",                  required=True, max_length=2))

    async def on_submit(self, interaction):
        sala_id = self.children[0].value.strip()
        senha   = self.children[1].value.strip()

        embed = discord.Embed(title="🏠 Informações da Sala", color=COR_INFO)
        embed.add_field(name="🆔 ID da Sala", value=f"`{sala_id}`",  inline=True)
        embed.add_field(name="🔑 Senha",      value=f"`{senha}`",    inline=True)
        embed.set_footer(text="Toque no ID ou senha para copiar")

        view = View(timeout=None)
        b1 = Button(label="📋 Copiar ID",    style=discord.ButtonStyle.secondary)
        b2 = Button(label="📋 Copiar Senha", style=discord.ButtonStyle.secondary)

        async def cb_id(inter):
            await inter.response.send_message(
                embed=discord.Embed(description=f"**ID:** `{sala_id}`", color=COR_INFO), ephemeral=True)
        async def cb_senha(inter):
            await inter.response.send_message(
                embed=discord.Embed(description=f"**Senha:** `{senha}`", color=COR_INFO), ephemeral=True)

        b1.callback, b2.callback = cb_id, cb_senha
        view.add_item(b1)
        view.add_item(b2)

        await interaction.response.send_message(embed=embed, view=view)

# ─────────────────── ROTEADOR ON_INTERACTION ───────────────────

@bot.event
async def on_interaction(interaction: discord.Interaction):
    if interaction.type != discord.InteractionType.component:
        return
    cid = interaction.data.get("custom_id", "")
    if cid.startswith("fq:"):
        await handle_fila_button(interaction)
    elif cid.startswith("pm:"):
        await handle_partida_button(interaction)

# ─────────────────── COMANDOS SLASH ───────────────────

@bot.tree.command(name="criar_filas", description="Configura e gerencia as filas de apostas")
async def criar_filas(interaction: discord.Interaction):
    dados = carregar_dados()
    if not tem_permissao(interaction, dados):
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Sem permissão", color=COR_ERRO), ephemeral=True)
        return
    await interaction.response.send_message(
        embed=build_painel_principal_embed(), view=FilaPrincipalView(), ephemeral=True)

@bot.tree.command(name="painel", description="Painel principal do bot")
async def painel(interaction: discord.Interaction):
    dados = carregar_dados()
    if not tem_permissao(interaction, dados):
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Sem permissão", color=COR_ERRO), ephemeral=True)
        return
    embed = discord.Embed(title="🎛️ Painel Principal", description="Acesse as configurações do bot.", color=COR_INFO)
    await interaction.response.send_message(embed=embed, view=PainelView(), ephemeral=True)

@bot.tree.command(name="filas_mediador", description="Painel da fila de mediadores")
async def filas_mediador(interaction: discord.Interaction):
    dados = carregar_dados()
    embed = build_fila_mediador_embed(dados)
    view  = FilaMediadorView()
    msg   = await interaction.channel.send(embed=embed, view=view)
    dados["fila_mediadores_canal_id"] = interaction.channel.id
    dados["fila_mediadores_msg_id"]   = msg.id
    salvar_dados(dados)
    await interaction.response.send_message(
        embed=discord.Embed(title="✅ Painel enviado!", color=COR_SUCESSO), ephemeral=True)

@bot.tree.command(name="enviar_salas", description="Envia informações de uma sala")
async def enviar_salas(interaction: discord.Interaction):
    dados = carregar_dados()
    if not pode_enviar_salas(interaction, dados):
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Sem permissão", color=COR_ERRO), ephemeral=True)
        return
    await interaction.response.send_modal(ModalEnviarSala())

@bot.tree.command(name="clear", description="Apaga mensagens de canais selecionados")
async def clear_cmd(interaction: discord.Interaction):
    dados = carregar_dados()
    if not tem_permissao(interaction, dados):
        await interaction.response.send_message(
            embed=discord.Embed(title="❌ Sem permissão", color=COR_ERRO), ephemeral=True)
        return
    embed = discord.Embed(
        title="🧹 Painel de Limpeza",
        description="Clique em **🔎 Buscar Canais** para selecionar até 30 canais e apagar mensagens.",
        color=COR_INFO
    )
    view = ClearView(interaction)
    await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

# ─────────────────── COMANDOS PREFIX ───────────────────

@bot.command(name="quantos")
async def quantos(ctx):
    await ctx.send("o davi tem 0,5 cm de pal🤣🤣")

@bot.command(name="p")
async def stats_cmd(ctx, membro: discord.Member = None):
    alvo = membro or ctx.author
    dados = carregar_dados()
    s = get_stats(dados, alvo.id)
    embed = discord.Embed(title=f"📊 Estatísticas — {alvo.display_name}", color=COR_INFO)
    embed.set_thumbnail(url=alvo.display_avatar.url)
    embed.add_field(name="🏆 Vitórias",       value=str(s.get("vitorias", 0)),     inline=True)
    embed.add_field(name="🤝 Vitórias W.O",   value=str(s.get("vitorias_wo", 0)),  inline=True)
    embed.add_field(name="💀 Derrotas",       value=str(s.get("derrotas", 0)),     inline=True)
    embed.add_field(name="🎮 Total Partidas", value=str(s.get("total_partidas", 0)), inline=True)
    await ctx.send(embed=embed)

# ─────────────────── EVENTOS ───────────────────

@bot.event
async def on_ready():
    bot.add_view(FilaMediadorView())
    bot.add_view(PainelView())
    await bot.tree.sync()
    print(f"✅ Bot online como {bot.user}")

# ─────────────────── INICIAR ───────────────────

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("Defina DISCORD_TOKEN no ambiente.")
bot.run(TOKEN)

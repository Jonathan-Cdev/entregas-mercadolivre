"""
=============================================================================
EXPORTAÇÃO DO FECHAMENTO MENSAL (Excel e PDF)
=============================================================================
Sem Streamlit e sem banco: recebe o DataFrame já preparado do mês e o dict de
`analytics.resumo()` e devolve os BYTES do arquivo (a interface entrega pelo
botão de download).

Decisão de projeto: os números do Excel são GRAVADOS COMO VALORES (não como
fórmulas). Motivo: o arquivo é um "retrato" do fechamento e, no celular, muitos
visualizadores (WhatsApp, Drive, pré-visualização) não calculam fórmulas
criadas por biblioteca e mostrariam células vazias. Se um dia o usuário quiser
planilha editável com fórmulas, troque aqui (ver README, seção de pendências).
=============================================================================
"""

import io
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import analytics as an
import config as cfg

AMARELO = "FFE600"      # cabeçalhos de tabela (amarelo do Mercado Livre)
AZUL = "2D3277"         # títulos (azul da marca)
TINTA = "333333"        # texto sobre o amarelo
FORMATO_MOEDA = '"R$" #,##0.00;[Red]-"R$" #,##0.00'   # o Excel exibe conforme o idioma do computador


def _agora() -> str:
    """Data e hora da geração do relatório, no horário de Brasília."""
    return datetime.now(ZoneInfo(cfg.FUSO)).strftime("%d/%m/%Y %H:%M")


def _obs(valor) -> str:
    """Observação como texto ('' se vazia/NaN)."""
    return "" if pd.isna(valor) or valor is None else str(valor)


# =============================================================================
# EXCEL
# =============================================================================
def gerar_excel(df: pd.DataFrame, res: dict, titulo: str) -> bytes:
    """Planilha com duas abas: 'Resumo' (indicadores e totais por turno) e 'Carregamentos' (detalhe)."""
    wb = Workbook()
    fonte = "Arial"
    cab_fill = PatternFill("solid", fgColor=AMARELO)
    cab_font = Font(name=fonte, bold=True, color=TINTA)
    borda = Border(*(Side(style="thin", color="D9D9D9"),) * 4)

    # ---------------- Aba Resumo ----------------
    ws = wb.active
    ws.title = "Resumo"
    ws["A1"] = titulo
    ws["A1"].font = Font(name=fonte, bold=True, size=14, color=AZUL)
    ws["A2"] = f"Gerado em {_agora()}"
    ws["A2"].font = Font(name=fonte, italic=True, size=9, color="6B7585")

    indicadores = [
        ("Líquido a receber", res["liquido"], "moeda"),
        ("Total de diárias (bruto)", res["bruto"], "moeda"),
        ("Descontos", res["descontos"], "moeda"),
        ("Dias trabalhados", res["dias"], "inteiro"),
        ("Carregamentos", res["cargas"], "inteiro"),
        ("Volumes (pacotes)", res["volumes"], "inteiro"),
        ("Devoluções (pacotes)", res["devolucoes"], "inteiro"),
        ("Média líquida por carregamento", res["media_por_carga"], "moeda"),
        ("Média líquida por dia trabalhado", res["media_por_dia"], "moeda"),
        ("Valor médio por volume (bruto)", res["valor_por_volume"], "moeda"),
        ("Taxa de devolução", res["taxa_devolucao"], "pct"),
    ]
    ws["A4"], ws["B4"] = "Indicador", "Valor"
    for c in ("A4", "B4"):
        ws[c].font, ws[c].fill = cab_font, cab_fill
    linha = 5
    for nome, valor, tipo in indicadores:
        ws.cell(linha, 1, nome).font = Font(name=fonte)
        cel = ws.cell(linha, 2, valor)
        cel.font = Font(name=fonte, bold=(linha == 5))
        cel.number_format = {"moeda": FORMATO_MOEDA, "inteiro": "#,##0", "pct": "0.0%"}[tipo]
        linha += 1

    linha += 1
    ws.cell(linha, 1, "Por turno").font = Font(name=fonte, bold=True, color=AZUL)
    linha += 1
    for j, nome in enumerate(["Turno", "Carregamentos", "Volumes", "Bruto", "Descontos", "Líquido"], start=1):
        c = ws.cell(linha, j, nome)
        c.font, c.fill = cab_font, cab_fill
    for _, t in an.por_turno(df).iterrows():
        linha += 1
        valores = [t["turno"], int(t["cargas"]), int(t["volumes"]), float(t["bruto"]),
                   float(t["descontos"]), float(t["liquido"])]
        for j, v in enumerate(valores, start=1):
            c = ws.cell(linha, j, v)
            c.font = Font(name=fonte)
            if j >= 4:
                c.number_format = FORMATO_MOEDA
    for col, largura in zip("ABCDEF", (36, 16, 12, 16, 16, 16)):
        ws.column_dimensions[col].width = largura

    # ---------------- Aba Carregamentos ----------------
    wd = wb.create_sheet("Carregamentos")
    cabecalho = ["Data", "Dia da semana", "Turno", "Carga do dia", "Volumes", "Devoluções",
                 "Valor da diária", "Descontos", "Líquido", "Observações"]
    for j, nome in enumerate(cabecalho, start=1):
        c = wd.cell(1, j, nome)
        c.font, c.fill, c.border = cab_font, cab_fill, borda
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, r in enumerate(df.itertuples(index=False), start=2):
        valores = [r.data.date(), r.dia_semana, r.turno, int(r.carga_no_dia), int(r.volumes),
                   int(r.devolucoes), float(r.valor_diaria), float(r.descontos), float(r.liquido),
                   _obs(r.observacoes)]
        for j, v in enumerate(valores, start=1):
            c = wd.cell(i, j, v)
            c.font, c.border = Font(name=fonte), borda
            if j == 1:
                c.number_format = "DD/MM/YYYY"
            elif j in (7, 8, 9):
                c.number_format = FORMATO_MOEDA
    ultima = len(df) + 2          # linha de totais
    wd.cell(ultima, 1, "TOTAL").font = Font(name=fonte, bold=True)
    totais = {5: res["volumes"], 6: res["devolucoes"], 7: res["bruto"], 8: res["descontos"], 9: res["liquido"]}
    for j, v in totais.items():
        c = wd.cell(ultima, j, v)
        c.font = Font(name=fonte, bold=True)
        c.border = Border(top=Side(style="medium", color=AZUL))
        if j >= 7:
            c.number_format = FORMATO_MOEDA
    for j, largura in enumerate((12, 16, 13, 12, 10, 12, 16, 14, 14, 36), start=1):
        wd.column_dimensions[get_column_letter(j)].width = largura
    wd.freeze_panes = "A2"
    wd.row_dimensions[1].height = 30

    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()


# =============================================================================
# PDF
# =============================================================================
def gerar_pdf(df: pd.DataFrame, res: dict, titulo: str) -> bytes:
    """Relatório A4 com indicadores, quadro por turno e tabela de todos os carregamentos.
    Usa só fontes padrão do PDF (Helvetica), que cobrem os acentos do português."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=18 * mm, title=titulo, author="Entregas Mercado Livre")
    estilos = getSampleStyleSheet()
    s_titulo = ParagraphStyle("t", parent=estilos["Title"], textColor=colors.HexColor("#" + AZUL),
                              fontSize=18, alignment=0, spaceAfter=2)
    s_sub = ParagraphStyle("s", parent=estilos["Normal"], textColor=colors.HexColor("#6B7585"), fontSize=8)
    s_h2 = ParagraphStyle("h2", parent=estilos["Heading2"], textColor=colors.HexColor("#222B3A"),
                          fontSize=11, spaceBefore=10, spaceAfter=4)
    s_cel = ParagraphStyle("c", parent=estilos["Normal"], fontSize=7.5, leading=9)

    def tabela(dados, larguras, alinhar_dir_a_partir=1, total=False):
        t = Table(dados, colWidths=larguras, repeatRows=1)
        estilo = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + AMARELO)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#" + TINTA)),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (alinhar_dir_a_partir, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F7F7")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D9D9D9")),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]
        if total:
            estilo += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                       ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#FFF9C2"))]
        t.setStyle(TableStyle(estilo))
        return t

    hist = [Paragraph(titulo, s_titulo), Paragraph(f"Gerado em {_agora()}", s_sub), Spacer(1, 6)]

    # Indicadores (4 colunas: rótulo, valor, rótulo, valor)
    ind = [
        ["Líquido a receber", an.br_moeda(res["liquido"]), "Dias trabalhados", an.br_num(res["dias"])],
        ["Total de diárias (bruto)", an.br_moeda(res["bruto"]), "Carregamentos", an.br_num(res["cargas"])],
        ["Descontos", an.br_moeda(res["descontos"]), "Volumes (pacotes)", an.br_num(res["volumes"])],
        ["Média líquida por carregamento", an.br_moeda(res["media_por_carga"]),
         "Devoluções (pacotes)", f'{an.br_num(res["devolucoes"])} ({an.br_pct(res["taxa_devolucao"])})'],
    ]
    t_ind = Table(ind, colWidths=[52 * mm, 33 * mm, 42 * mm, 33 * mm])
    t_ind.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"), ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
        ("FONTSIZE", (1, 0), (1, 0), 11), ("TEXTCOLOR", (1, 0), (1, 0), colors.HexColor("#00A650")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#" + AZUL)),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFDE6")),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    hist += [t_ind]

    # Por turno
    turnos = an.por_turno(df)
    if not turnos.empty:
        dados = [["Turno", "Carreg.", "Volumes", "Bruto", "Descontos", "Líquido"]]
        for _, t in turnos.iterrows():
            dados.append([t["turno"], an.br_num(t["cargas"]), an.br_num(t["volumes"]),
                          an.br_moeda(t["bruto"]), an.br_moeda(t["descontos"]), an.br_moeda(t["liquido"])])
        hist += [Paragraph("Por turno", s_h2),
                 tabela(dados, [34 * mm, 20 * mm, 22 * mm, 33 * mm, 33 * mm, 33 * mm])]

    # Detalhe
    hist.append(Paragraph("Carregamentos do mês", s_h2))
    dados = [["Data", "Dia", "Turno", "Vol.", "Dev.", "Diária", "Desc.", "Líquido", "Obs."]]
    for r in df.itertuples(index=False):
        dados.append([r.data.strftime("%d/%m/%Y"), cfg.DIAS_SEMANA_CURTO[r.data.weekday()], r.turno,
                      an.br_num(r.volumes), an.br_num(r.devolucoes), an.br_moeda(r.valor_diaria),
                      an.br_moeda(r.descontos), an.br_moeda(r.liquido), Paragraph(_obs(r.observacoes), s_cel)])
    dados.append(["TOTAL", "", "", an.br_num(res["volumes"]), an.br_num(res["devolucoes"]),
                  an.br_moeda(res["bruto"]), an.br_moeda(res["descontos"]), an.br_moeda(res["liquido"]), ""])
    hist.append(tabela(dados, [21 * mm, 11 * mm, 20 * mm, 11 * mm, 11 * mm, 25 * mm, 22 * mm, 25 * mm, 34 * mm],
                       alinhar_dir_a_partir=3, total=True))

    def rodape(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#6B7585"))
        canvas.drawString(15 * mm, 10 * mm, "Entregas Mercado Livre - controle pessoal")
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Página {doc_.page}")
        canvas.restoreState()

    doc.build(hist, onFirstPage=rodape, onLaterPages=rodape)
    return buf.getvalue()

"""Modelos editáveis de currículo: somente estrutura, sem dados pessoais de terceiros."""
from io import BytesIO
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Cm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from portal import normalize, row_levels

MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
LEVELS = ["Júnior", "Pleno", "Sênior", "Estágio / início de carreira", "Não informado"]
# Exemplos de temas para selecionar apenas quando correspondam à experiência real.
AREAS = {
    "Educação": ("Planejamento pedagógico", "Didática", "Avaliação de aprendizagem", "Tecnologias educacionais"),
    "Financeiro": ("Análise financeira", "Orçamento e controle", "Excel", "Indicadores financeiros"),
    "Tecnologia": ("Desenvolvimento de software", "Git", "Testes", "Arquitetura"),
    "Administrativo": ("Gestão de processos", "Controle documental", "Excel", "Organização de rotinas"),
    "Comercial": ("Prospecção", "Negociação", "CRM", "Conversão e metas"),
    "Saúde": ("Protocolos assistenciais", "Qualidade e segurança", "Registros", "Atendimento humanizado"),
    "Marketing": ("Campanhas", "Segmentação", "Análise de métricas", "Conteúdo"),
    "RH": ("Recrutamento e seleção", "Desenvolvimento de pessoas", "Indicadores de RH", "Comunicação interna"),
    "Terceiro setor": ("Gestão de projetos sociais", "Mobilização de recursos", "Prestação de contas", "Indicadores de impacto"),
    "Bancos": ("Produtos financeiros", "Análise de risco", "Relacionamento com clientes", "Controles e compliance"),
    "Dados e IA": ("SQL", "Python", "Qualidade de dados", "Visualização e análise de dados"),
    "Design e Criatividade": ("Pesquisa com usuários", "Figma", "Prototipagem", "Portfólio"),
    "Jurídico e Compliance": ("Análise normativa", "Contratos", "Controles internos", "Gestão de riscos"),
    "Logística e Operações": ("Gestão de estoques", "Indicadores operacionais", "Planejamento", "Melhoria contínua"),
    "Engenharia": ("Projetos técnicos", "Análise de requisitos", "Qualidade", "Normas técnicas"),
    "Produto e Projetos": ("Descoberta de produto", "Priorização", "Roadmap", "Métricas e stakeholders"),
    "Atendimento ao Cliente": ("Resolução de solicitações", "CRM", "SLA", "Satisfação do cliente"),
    "Varejo e E-commerce": ("Gestão de pedidos", "Indicadores de vendas", "Sortimento", "Experiência do cliente"),
    "Seguros": ("Análise de riscos", "Produtos de seguros", "Sinistros", "Relacionamento"),
    "Comunicação e Conteúdo": ("Redação", "Planejamento editorial", "Comunicação multicanal", "Métricas"),
    "Turismo e Hotelaria": ("Atendimento", "Reservas", "Operações", "Idiomas"),
    "Energia e Sustentabilidade": ("Indicadores ESG", "Gestão ambiental", "Projetos", "Eficiência energética"),
    "Pesquisa e Ciência": ("Metodologia de pesquisa", "Análise de dados", "Revisão de literatura", "Comunicação científica"),
    "Imobiliário": ("Prospecção", "Análise de mercado", "Negociação", "Documentação"),
    "Indústria": ("Processos produtivos", "Segurança", "Controle de qualidade", "Melhoria contínua"),
    "Outros": ("Conhecimentos específicos do cargo", "Ferramentas da área", "Processos", "Resultados"),
}
ROLE_HINTS = [
    (("analytics engineer", "engenheiro de dados", "data engineer"), ("SQL", "Python", "Pipelines / ETL", "Modelagem e qualidade de dados")),
    (("analista de dados", "data analyst", "business intelligence", "analista de bi"), ("SQL", "Indicadores", "Power BI / Looker", "Análise de negócio")),
    (("cientista de dados", "data scientist", "machine learning"), ("Python", "Estatística", "Validação de modelos", "Machine learning")),
    (("desenvolvedor", "developer", "software engineer", "engenheiro de software"), ("Linguagens relevantes", "Git", "Testes", "APIs / sistemas")),
    (("designer", "ux", "ui designer"), ("Pesquisa", "Figma", "Prototipagem", "Portfólio")),
    (("product manager", "product owner", "gerente de produto"), ("Discovery", "Roadmap", "Priorização", "Métricas de produto")),
    (("recrutador", "recruiter", "talent acquisition"), ("Recrutamento", "Entrevistas", "ATS", "Indicadores de seleção")),
    (("contador", "contabil", "accountant"), ("Contabilidade", "Conciliação", "Fechamento", "Normas aplicáveis")),
    (("analista de credito", "credit analyst"), ("Análise de crédito", "Risco", "Indicadores financeiros", "Políticas de crédito")),
    (("gerente de relacionamento", "relationship manager"), ("Carteira de clientes", "Negociação", "Produtos financeiros", "Metas e qualidade")),
    (("customer success", "sucesso do cliente"), ("Retenção", "Onboarding", "CRM", "Satisfação")),
    (("professor", "docente", "teacher"), ("Planejamento de aulas", "Didática", "Avaliação", "Conteúdo da disciplina")),
    (("enfermeiro", "enfermeira", "nurse"), ("Assistência", "Segurança do paciente", "Protocolos", "Registro profissional, se exigido")),
    (("advogado", "advogada", "lawyer"), ("Análise jurídica", "Contratos", "Pesquisa normativa", "Registro profissional, se exigido")),
    (("gerente de projetos", "project manager"), ("Planejamento", "Escopo e riscos", "Cronograma", "Stakeholders")),
]
LEVEL_ADVICE = {
    "Júnior": "Priorize conhecimentos, projetos, experiências iniciais e entregas concretas.",
    "Pleno": "Destaque autonomia, complexidade das entregas, colaboração e indicadores de resultado.",
    "Sênior": "Destaque decisões, liderança técnica ou de equipe, escala, estratégia e impacto mensurável.",
    "Estágio / início de carreira": "Priorize formação, projetos acadêmicos, cursos, voluntariado e habilidades comprováveis.",
    "Não informado": "Use o nível que corresponde à sua experiência; confirme os requisitos na descrição oficial.",
}

def recommend(cargo, setor, nivel="Não informado"):
    title = normalize(cargo)
    skills = next((hints for terms, hints in ROLE_HINTS if any(term in title for term in terms)),
                  AREAS.get(setor, AREAS["Outros"]))
    return {"cargo": str(cargo or setor).strip()[:160], "setor": setor,
            "nivel": nivel if nivel in LEVELS else "Não informado", "skills": skills}

def for_job(row):
    levels = row_levels(row)
    level = levels[0] if len(levels) == 1 else "Não informado"
    if level == "Outros níveis" and any(word in normalize(row.get("cargo")) for word in ("estag", "intern", "aprendiz", "trainee")):
        level = "Estágio / início de carreira"
    return recommend(row.get("cargo"), row.get("setor", "Outros"), level)

def build_docx(model):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.8)
    section.left_margin = section.right_margin = Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(11)
    normal.font.color.rgb = RGBColor(0, 0, 0)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.05
    for name in ("Heading 1", "Heading 2"):
        style = doc.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(13)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(9)
        style.paragraph_format.space_after = Pt(4)

    def heading(name):
        p = doc.add_heading(name, level=1)
        pp = p._p.get_or_add_pPr()
        border = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        for k, v in {"val":"single","sz":"4","space":"2","color":"333333"}.items():
            bottom.set(qn("w:"+k), v)
        border.append(bottom)
        pp.append(border)

    def line(text, bold=False, center=False, size=None):
        p = doc.add_paragraph()
        if center: p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = bold
        if size: run.font.size = Pt(size)
        return p

    def bullet(text):
        line("• " + text)

    early = model["nivel"] == "Estágio / início de carreira"
    line("[Nome completo]", True, True, 20)
    line("[Cidade / UF] | [Telefone] | [E-mail]", center=True)
    line("[LinkedIn] | [Portfólio ou GitHub, se pertinente]", center=True)
    line(model["cargo"] + " | [Principais competências comprovadas]", True, True, 11)
    heading("Resumo Profissional")
    line("[Sua área de formação, experiência relevante e principais entregas em 3 a 4 linhas. Adapte o resumo aos requisitos reais da vaga.]")
    def education():
        heading("Formação Acadêmica")
        line("[Instituição]", True)
        line("[Curso] – [Concluído ou previsão de conclusão]")
    if early: education()
    heading("Experiência Profissional")
    line("[Empresa, organização ou projeto]", True)
    line("Cargo: [Cargo exercido] | Período: [Mês/ano – Mês/ano]")
    for hint in model["skills"][:3]:
        bullet(f"{hint}: [Descreva o que realizou de verdade, como e qual foi o resultado.]")
    bullet("[Outra entrega relevante: ação, escopo e impacto mensurável, se houver.]")
    if not early: education()
    heading("Competências Técnicas")
    line("[Inclua somente as habilidades que possui; possíveis temas da área: " + ", ".join(model["skills"]) + ".]")
    heading("Projetos")
    line("[Nome do projeto e link, se houver]", True)
    bullet("[Problema, solução, ferramentas e resultado comprovável.]")
    heading("Cursos e Certificações")
    line("[Curso ou certificação relevante – Instituição, ano]")
    heading("Idiomas")
    line("[Idioma – Nível real de proficiência]")
    heading("Atividades Complementares")
    line("[Voluntariado, pesquisa, liderança ou outras experiências relevantes – período e contribuição]")
    doc.core_properties.title = "Modelo de currículo – " + model["cargo"]
    doc.core_properties.author = "Me Nota, Recruta!"
    doc.core_properties.subject = "Modelo editável em branco; substitua os campos e exclua os não pertinentes."
    data = BytesIO()
    doc.save(data)
    return data.getvalue()

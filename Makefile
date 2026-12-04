EDICAO ?= 2026-12
PY = uv run python -m

.PHONY: ajuda baixar construir validar relatorio changelog semanal testar verificar publicar preservar site previa

ajuda: ## Lista os alvos
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

baixar: ## Baixa as páginas de dublador da wiki de origem para .cache/bruto (FORCAR=1 rebaixa)
	$(PY) dublagem_brasil.baixar $(if $(FORCAR),--forcar,)

construir: ## Gera dist/$(EDICAO)/ a partir do bruto
	$(PY) dublagem_brasil.construir $(EDICAO)

validar: ## Confere dist/$(EDICAO)/ contra schema/datapackage.yaml e as invariantes
	$(PY) dublagem_brasil.validar $(EDICAO)

relatorio: ## Gera docs/qualidade/$(EDICAO).md e os blocos gerados do README e da ficha
	$(PY) dublagem_brasil.relatorio $(EDICAO)

changelog: ## Acrescenta a edição ao CHANGELOG.md (ANTERIOR=dist/<edição anterior> para o diff; CODIGO="texto" resume o código)
	$(PY) dublagem_brasil.mudancas $(EDICAO) $(if $(ANTERIOR),--anterior $(ANTERIOR),) $(if $(CODIGO),--codigo "$(CODIGO)",)

semanal: ## Rotina semanal: baixa a wiki, constrói a edição candidata e compara com a última publicada
	uv run --group publicar python -m dublagem_brasil.semanal

testar: ## Roda os testes
	uv run pytest -q

verificar: testar validar ## Testes e validação da edição

publicar: ## Ensaio da publicação no GitHub e no Hugging Face (PUBLICA=1 envia de verdade)
	uv run --group publicar python -m dublagem_brasil.publicar $(EDICAO) $(if $(PUBLICA),--publica,)

preservar: ## Ensaio da cópia de preservação no Internet Archive (ENVIA=1 envia; precisa de IA_ACCESS_KEY e IA_SECRET_KEY no .env)
	uv run --group publicar python -m dublagem_brasil.preservar $(EDICAO) $(if $(ENVIA),--envia,)

site: ## Gera o site estático em dist/site a partir de dist/$(EDICAO)/ (URL=https://... troca o endereço público)
	$(PY) dublagem_brasil.paginas $(EDICAO) $(if $(URL),--url $(URL),)

previa: ## Serve dist/site em http://localhost:8000 como a Cloudflare (cabeçalhos e página única)
	$(PY) dublagem_brasil.paginas --servir dist/site

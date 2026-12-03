EDICAO ?= 2026-12
PY = uv run python -m

.PHONY: ajuda baixar comparar construir validar relatorio testar verificar publicar

ajuda: ## Lista os alvos
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

baixar: ## Baixa as páginas de dublador da wiki de origem para .cache/bruto (FORCAR=1 rebaixa)
	$(PY) dublagem_brasil.baixar $(if $(FORCAR),--forcar,)

comparar: ## Compara o parser com a base de referência do espelho (docs/qualidade/comparacao-espelho.md)
	$(PY) dublagem_brasil.comparar

construir: ## Gera dist/$(EDICAO)/ a partir do bruto
	$(PY) dublagem_brasil.construir $(EDICAO)

validar: ## Confere dist/$(EDICAO)/ contra schema/datapackage.yaml e as invariantes
	$(PY) dublagem_brasil.validar $(EDICAO)

relatorio: ## Gera docs/qualidade/$(EDICAO).md e os blocos gerados do README e da ficha
	$(PY) dublagem_brasil.relatorio $(EDICAO)

testar: ## Roda os testes
	uv run pytest -q

verificar: testar validar ## Testes e validação da edição

publicar: ## Ensaio da publicação no GitHub e no Hugging Face (PUBLICA=1 envia de verdade; só a pedido do dono)
	uv run --group publicar python -m dublagem_brasil.publicar $(EDICAO) $(if $(PUBLICA),--publica,)

#!/bin/bash
# fallback-fix.sh - Script principal do skill

set -e

show_usage() {
    echo "Uso: openclaw skills run fallback-fix [--restore]"
    echo ""
    echo "Opções:"
    echo "  --restore    Restaura/reconfigura os fallbacks na ordem padrão"
    echo "  --status     Mostra configuração atual (padrão)"
    echo ""
}

show_status() {
    echo "=== OPENCLAW FALLBACK FIX - STATUS ==="
    echo ""
    echo "📊 Configuração Atual:"
    echo ""
    openclaw models status 2>/dev/null | grep -E "Default|Fallbacks" || echo "  Status não disponível"
    echo ""
    echo "📋 Ordem dos Fallbacks:"
    openclaw models fallbacks list 2>/dev/null | grep "^-" | nl || echo "  Lista não disponível"
    echo ""
}

do_restore() {
    echo "=== OPENCLAW FALLBACK FIX - RESTORE ==="
    echo ""
    echo "Restaurando configuração de modelos..."
    echo ""
    
    # Definir primary
    echo "1️⃣  Definindo Primary: kimi-coding/k2p5"
    openclaw models set kimi-coding/k2p5 2>/dev/null
    echo "   ✅ Primary configurado"
    echo ""
    
    # Limpar fallbacks existentes
    echo "2️⃣  Limpando fallbacks atuais..."
    openclaw models fallbacks clear 2>/dev/null
    echo "   ✅ Fallbacks limpos"
    echo ""
    
    # Adicionar na ordem correta
    echo "3️⃣  Adicionando fallbacks na ordem:"
    
    openclaw models fallbacks add openai-codex/gpt-5.3-codex 2>/dev/null
    echo "   ✅ #1 openai-codex/gpt-5.3-codex"
    
    openclaw models fallbacks add minimax/MiniMax-M2.7 2>/dev/null
    echo "   ✅ #2 minimax/MiniMax-M2.7"
    
    openclaw models fallbacks add anthropic/claude-opus-4-6 2>/dev/null
    echo "   ✅ #3 anthropic/claude-opus-4-6"
    
    openclaw models fallbacks add zai/glm-4.7 2>/dev/null
    echo "   ✅ #4 zai/glm-4.7"
    
    openclaw models fallbacks add anthropic/claude-sonnet-4-6 2>/dev/null
    echo "   ✅ #5 anthropic/claude-sonnet-4-6"
    
    openclaw models fallbacks add openai-codex/gpt-5.2 2>/dev/null
    echo "   ✅ #6 openai-codex/gpt-5.2"
    
    echo ""
    echo "✅ Configuração restaurada com sucesso!"
    echo ""
    show_status
}

# Main
case "${1:-}" in
    --help|-h)
        show_usage
        ;;
    --restore|-r)
        do_restore
        ;;
    --status|-s|"")
        show_status
        ;;
    *)
        echo "❌ Opção desconhecida: $1"
        show_usage
        exit 1
        ;;
esac

"""
Núcleo do Clode: lê os eventos escritos pelos hooks do Claude Code e decide
em que estado está o boneco e o que ele deve dizer.

Sem dependências de GUI, para poder ser testado sozinho.
"""

import json
import os
import random
import time

HOME = os.path.expanduser("~")
BUDDY_DIR = os.path.join(HOME, ".clode")
EVENTS_FILE = os.path.join(BUDDY_DIR, "events.jsonl")

# Estados possíveis
IDLE = "idle"        # nada a acontecer
THINKING = "thinking"  # recebeu um pedido, ainda não usou ferramentas
WORKING = "working"    # a correr uma ferramenta
WAITING = "waiting"    # o Claude precisa de resposta tua
DONE = "done"          # acabou de terminar uma tarefa
BACKGROUND = "background"  # lancou algo em segundo plano e fechou o turno
LOST = "lost"          # a sessao morreu enquanto havia trabalho a decorrer

# ----------------------------------------------------------------------
# Textos. Duas línguas de origem; acrescentar outra é copiar um bloco.
# ----------------------------------------------------------------------
IDIOMAS = {
    "en": {
        "nome": "English",
        "tools": {
            "Bash": "running a command",
            "Read": "reading files",
            "Write": "writing a file",
            "Edit": "editing code",
            "MultiEdit": "editing several spots",
            "Glob": "looking for files",
            "Grep": "digging through the code",
            "Task": "handing off to a subagent",
            "WebFetch": "fetching a page",
            "WebSearch": "searching the web",
            "NotebookEdit": "poking at the notebook",
            "TodoWrite": "sorting the todo list",
        },
        "tool_generico": "using %s",
        "ola": "Hey. I will keep you company.",
        "com_tempo": "%s (%s)",
        "estimativa": "Still going. Maybe %s left.",
        "decorrido": "Been at this for %s.",
        "acabou": "Done! Took %s.",
        "bg": "Still running in the background (%s).",
        "perdido": "\u26a0 Session ended \u2014 your background task was killed.",
        IDLE: [
            "Here if you need me.",
            "All quiet for now.",
            "Waiting for something to do.",
            "Drag me anywhere you like.",
            "Right click to shut me up.",
        ],
        THINKING: [
            "Thinking it over...",
            "Let me work through this.",
            "Putting a plan together.",
            "This might take a while.",
        ],
        WORKING: [
            "Still halfway through.",
            "Everything is still moving.",
            "I did not crash, promise.",
            "This one is chunky.",
            "It takes what it takes.",
        ],
        WAITING: [
            "I need you over here!",
            "Waiting on you.",
            "Answer me when you can.",
        ],
        DONE: [
            "Finished!",
            "That is done.",
            "All wrapped up.",
            "Mission complete.",
        ],
    },
    "pt": {
        "nome": "Português",
        "tools": {
            "Bash": "a correr um comando",
            "Read": "a ler ficheiros",
            "Write": "a escrever um ficheiro",
            "Edit": "a editar código",
            "MultiEdit": "a editar vários sítios",
            "Glob": "a procurar ficheiros",
            "Grep": "a vasculhar o código",
            "Task": "a delegar num subagente",
            "WebFetch": "a ir buscar uma página",
            "WebSearch": "a pesquisar na web",
            "NotebookEdit": "a mexer no notebook",
            "TodoWrite": "a organizar a lista",
        },
        "tool_generico": "a usar %s",
        "ola": "Olá. Vou ficar aqui contigo.",
        "com_tempo": "%s (%s)",
        "estimativa": "A trabalhar. Devem faltar uns %s.",
        "decorrido": "Nisto há %s já.",
        "acabou": "Acabei! Levou %s.",
        "bg": "Ainda a correr em segundo plano (%s).",
        "perdido": "\u26a0 A sess\u00e3o terminou \u2014 a tarefa em segundo plano morreu.",
        IDLE: [
            "Estou aqui se precisares.",
            "Tudo calmo por agora.",
            "À espera de trabalho.",
            "Podes arrastar-me para onde quiseres.",
            "Botão direito para me calares.",
        ],
        THINKING: [
            "A pensar no assunto...",
            "Deixa-me processar isto.",
            "A montar o plano.",
            "Isto pode demorar um bocado.",
        ],
        WORKING: [
            "Ainda vou a meio.",
            "Continua tudo a andar.",
            "Não desliguei, prometo.",
            "Isto está a dar trabalho.",
            "Vai levar o tempo que levar.",
        ],
        WAITING: [
            "Preciso de ti aqui!",
            "Estou à tua espera.",
            "Dá-me uma resposta quando puderes.",
        ],
        DONE: [
            "Terminado!",
            "Está feito.",
            "Acabei. Vai ver.",
            "Missão cumprida.",
        ],
    },
    "es": {
        "nome": "Español",
        "tools": {
            "Bash": "ejecutando un comando",
            "Read": "leyendo archivos",
            "Write": "escribiendo un archivo",
            "Edit": "editando código",
            "MultiEdit": "editando varios sitios",
            "Glob": "buscando archivos",
            "Grep": "rebuscando en el código",
            "Task": "delegando en un subagente",
            "WebFetch": "trayendo una página",
            "WebSearch": "buscando en la web",
            "NotebookEdit": "toqueteando el notebook",
            "TodoWrite": "ordenando la lista",
        },
        "tool_generico": "usando %s",
        "ola": "Hola. Te hago compañía.",
        "com_tempo": "%s (%s)",
        "estimativa": "Sigo en ello. Faltarán unos %s.",
        "decorrido": "Llevo %s con esto.",
        "acabou": "¡Listo! Tardó %s.",
        "bg": "Sigue corriendo en segundo plano (%s).",
        "perdido": "\u26a0 La sesi\u00f3n termin\u00f3 \u2014 la tarea en segundo plano muri\u00f3.",
        IDLE: [
            "Aquí estoy si me necesitas.",
            "Todo tranquilo por ahora.",
            "Esperando trabajo.",
            "Arrástrame a donde quieras.",
            "Clic derecho para callarme.",
        ],
        THINKING: [
            "Dándole vueltas...",
            "Dejame procesar esto.",
            "Armando el plan.",
            "Esto puede tardar un rato.",
        ],
        WORKING: [
            "Voy por la mitad.",
            "Todo sigue en marcha.",
            "No me he colgado, lo prometo.",
            "Este es de los gordos.",
            "Tardará lo que tarde.",
        ],
        WAITING: [
            "¡Te necesito aquí!",
            "Te estoy esperando.",
            "Respóndeme cuando puedas.",
        ],
        DONE: [
            "¡Terminado!",
            "Ya está.",
            "Todo listo.",
            "Misión cumplida.",
        ],
    },
    "fr": {
        "nome": "Français",
        "tools": {
            "Bash": "exécute une commande",
            "Read": "lit des fichiers",
            "Write": "écrit un fichier",
            "Edit": "modifie du code",
            "MultiEdit": "modifie plusieurs endroits",
            "Glob": "cherche des fichiers",
            "Grep": "fouille le code",
            "Task": "délègue à un sous-agent",
            "WebFetch": "récupère une page",
            "WebSearch": "cherche sur le web",
            "NotebookEdit": "bidouille le notebook",
            "TodoWrite": "range la liste",
        },
        "tool_generico": "utilise %s",
        "ola": "Salut. Je te tiens compagnie.",
        "com_tempo": "%s (%s)",
        "estimativa": "Toujours en cours. Encore %s environ.",
        "decorrido": "Je suis dessus depuis %s.",
        "acabou": "Fini ! Ça a pris %s.",
        "bg": "Toujours en cours en arri\u00e8re-plan (%s).",
        "perdido": "\u26a0 Session termin\u00e9e \u2014 la t\u00e2che en arri\u00e8re-plan a \u00e9t\u00e9 tu\u00e9e.",
        IDLE: [
            "Là si tu as besoin.",
            "Tout est calme.",
            "J'attends du travail.",
            "Déplace-moi où tu veux.",
            "Clic droit pour me faire taire.",
        ],
        THINKING: [
            "Je réfléchis...",
            "Laisse-moi traiter ça.",
            "Je monte le plan.",
            "Ça risque de prendre un moment.",
        ],
        WORKING: [
            "J'en suis à la moitié.",
            "Tout avance encore.",
            "Je n'ai pas planté, promis.",
            "Celui-la est costaud.",
            "Ça prendra le temps qu'il faut.",
        ],
        WAITING: [
            "J'ai besoin de toi ici !",
            "Je t'attends.",
            "Réponds-moi quand tu peux.",
        ],
        DONE: [
            "Terminé !",
            "C'est fait.",
            "Tout est bouclé.",
            "Mission accomplie.",
        ],
    },
    "de": {
        "nome": "Deutsch",
        "tools": {
            "Bash": "führt einen Befehl aus",
            "Read": "liest Dateien",
            "Write": "schreibt eine Datei",
            "Edit": "bearbeitet Code",
            "MultiEdit": "bearbeitet mehrere Stellen",
            "Glob": "sucht Dateien",
            "Grep": "durchwühlt den Code",
            "Task": "gibt an einen Subagenten ab",
            "WebFetch": "holt eine Seite",
            "WebSearch": "sucht im Web",
            "NotebookEdit": "werkelt am Notebook",
            "TodoWrite": "sortiert die Liste",
        },
        "tool_generico": "nutzt %s",
        "ola": "Hallo. Ich leiste dir Gesellschaft.",
        "com_tempo": "%s (%s)",
        "estimativa": "Läuft noch. Etwa %s übrig.",
        "decorrido": "Bin seit %s dran.",
        "acabou": "Fertig! Hat %s gedauert.",
        "bg": "L\u00e4uft noch im Hintergrund (%s).",
        "perdido": "\u26a0 Sitzung beendet \u2014 der Hintergrund-Task wurde abgebrochen.",
        IDLE: [
            "Bin da, wenn du mich brauchst.",
            "Gerade ist alles ruhig.",
            "Warte auf Arbeit.",
            "Zieh mich hin wo du willst.",
            "Rechtsklick und ich bin still.",
        ],
        THINKING: [
            "Ich denke nach...",
            "Lass mich das durchgehen.",
            "Baue gerade den Plan.",
            "Das könnte dauern.",
        ],
        WORKING: [
            "Bin etwa auf der Hälfte.",
            "Läuft alles weiter.",
            "Ich hänge nicht, versprochen.",
            "Der hier ist ein Brocken.",
            "Dauert so lange wie es dauert.",
        ],
        WAITING: [
            "Ich brauche dich hier!",
            "Ich warte auf dich.",
            "Antworte wenn du kannst.",
        ],
        DONE: [
            "Fertig!",
            "Das wäre erledigt.",
            "Alles abgeschlossen.",
            "Auftrag erfüllt.",
        ],
    },
    "it": {
        "nome": "Italiano",
        "tools": {
            "Bash": "sta eseguendo un comando",
            "Read": "sta leggendo file",
            "Write": "sta scrivendo un file",
            "Edit": "sta modificando codice",
            "MultiEdit": "sta modificando più punti",
            "Glob": "sta cercando file",
            "Grep": "sta frugando nel codice",
            "Task": "sta delegando a un subagente",
            "WebFetch": "sta scaricando una pagina",
            "WebSearch": "sta cercando sul web",
            "NotebookEdit": "sta armeggiando col notebook",
            "TodoWrite": "sta sistemando la lista",
        },
        "tool_generico": "sta usando %s",
        "ola": "Ciao. Ti tengo compagnia.",
        "com_tempo": "%s (%s)",
        "estimativa": "Sto ancora andando. Forse %s.",
        "decorrido": "Sono qui da %s.",
        "acabou": "Fatto! Ci ho messo %s.",
        "bg": "Ancora in esecuzione in background (%s).",
        "perdido": "\u26a0 Sessione terminata \u2014 il task in background \u00e8 stato ucciso.",
        IDLE: [
            "Sono qui se ti serve.",
            "Tutto tranquillo per ora.",
            "Aspetto qualcosa da fare.",
            "Trascinami dove vuoi.",
            "Tasto destro e sto zitto.",
        ],
        THINKING: [
            "Ci sto pensando...",
            "Fammi elaborare.",
            "Sto mettendo giu il piano.",
            "Potrebbe volerci un po'.",
        ],
        WORKING: [
            "Sono a metà strada.",
            "Va ancora tutto avanti.",
            "Non mi sono bloccato, promesso.",
            "Questo è bello grosso.",
            "Ci vuole il tempo che ci vuole.",
        ],
        WAITING: [
            "Ho bisogno di te qui!",
            "Ti sto aspettando.",
            "Rispondimi quando puoi.",
        ],
        DONE: [
            "Finito!",
            "È fatta.",
            "Tutto sistemato.",
            "Missione compiuta.",
        ],
    },
    "zh": {
        "nome": "\u4e2d\u6587",
        "tools": {
            "Bash": "\u6b63\u5728\u6267\u884c\u547d\u4ee4",
            "Read": "\u6b63\u5728\u8bfb\u53d6\u6587\u4ef6",
            "Write": "\u6b63\u5728\u5199\u5165\u6587\u4ef6",
            "Edit": "\u6b63\u5728\u4fee\u6539\u4ee3\u7801",
            "MultiEdit": "\u6b63\u5728\u591a\u5904\u4fee\u6539",
            "Glob": "\u6b63\u5728\u67e5\u627e\u6587\u4ef6",
            "Grep": "\u6b63\u5728\u641c\u7d22\u4ee3\u7801",
            "Task": "\u4ea4\u7ed9\u5b50\u4ee3\u7406\u5904\u7406",
            "WebFetch": "\u6b63\u5728\u83b7\u53d6\u7f51\u9875",
            "WebSearch": "\u6b63\u5728\u641c\u7d22\u7f51\u7edc",
            "NotebookEdit": "\u6b63\u5728\u7f16\u8f91\u7b14\u8bb0\u672c",
            "TodoWrite": "\u6b63\u5728\u6574\u7406\u4efb\u52a1\u5217\u8868",
        },
        "tool_generico": "\u6b63\u5728\u4f7f\u7528 %s",
        "ola": "\u55e8\uff0c\u6211\u6765\u966a\u4f60\u3002",
        "com_tempo": "%s\uff08%s\uff09",
        "estimativa": "\u8fd8\u5728\u8dd1\uff0c\u5927\u6982\u8fd8\u8981 %s\u3002",
        "decorrido": "\u5df2\u7ecf\u5f04\u4e86 %s\u3002",
        "acabou": "\u5b8c\u6210\uff01\u7528\u4e86 %s\u3002",
        "bg": "\u4ecd\u5728\u540e\u53f0\u8fd0\u884c\uff08%s\uff09\u3002",
        "perdido": "\u26a0 \u4f1a\u8bdd\u5df2\u7ed3\u675f \u2014 \u540e\u53f0\u4efb\u52a1\u88ab\u4e2d\u65ad\u4e86\u3002",
        IDLE: [
            "\u9700\u8981\u6211\u7684\u8bdd\u6211\u5c31\u5728\u8fd9\u3002",
            "\u73b0\u5728\u4e00\u5207\u5b89\u9759\u3002",
            "\u7b49\u7740\u5e72\u6d3b\u3002",
            "\u60f3\u628a\u6211\u62d6\u5230\u54ea\u90fd\u884c\u3002",
            "\u53f3\u952e\u5c31\u80fd\u8ba9\u6211\u95ed\u5634\u3002",
        ],
        THINKING: [
            "\u6b63\u5728\u60f3\u2026",
            "\u8ba9\u6211\u7406\u4e00\u7406\u3002",
            "\u5728\u642d\u65b9\u6848\u3002",
            "\u8fd9\u4e2a\u53ef\u80fd\u8981\u4e00\u4f1a\u513f\u3002",
        ],
        WORKING: [
            "\u624d\u5230\u4e00\u534a\u3002",
            "\u4e00\u5207\u8fd8\u5728\u8fd0\u884c\u3002",
            "\u6211\u6ca1\u5361\u4f4f\uff0c\u771f\u7684\u3002",
            "\u8fd9\u4e2a\u6d3b\u4e0d\u5c0f\u3002",
            "\u8be5\u591a\u4e45\u5c31\u591a\u4e45\u3002",
        ],
        WAITING: [
            "\u8fd9\u8fb9\u9700\u8981\u4f60\uff01",
            "\u5728\u7b49\u4f60\u3002",
            "\u65b9\u4fbf\u7684\u65f6\u5019\u56de\u6211\u4e00\u58f0\u3002",
        ],
        DONE: [
            "\u5b8c\u6210\u4e86\uff01",
            "\u641e\u5b9a\u3002",
            "\u5168\u90e8\u5904\u7406\u597d\u4e86\u3002",
            "\u4efb\u52a1\u5b8c\u6210\u3002",
        ],
    },
    "ja": {
        "nome": "\u65e5\u672c\u8a9e",
        "tools": {
            "Bash": "\u30b3\u30de\u30f3\u30c9\u3092\u5b9f\u884c\u4e2d",
            "Read": "\u30d5\u30a1\u30a4\u30eb\u3092\u8aad\u307f\u4e2d",
            "Write": "\u30d5\u30a1\u30a4\u30eb\u3092\u66f8\u304d\u4e2d",
            "Edit": "\u30b3\u30fc\u30c9\u3092\u7de8\u96c6\u4e2d",
            "MultiEdit": "\u8907\u6570\u7b87\u6240\u3092\u7de8\u96c6\u4e2d",
            "Glob": "\u30d5\u30a1\u30a4\u30eb\u3092\u63a2\u3057\u4e2d",
            "Grep": "\u30b3\u30fc\u30c9\u3092\u691c\u7d22\u4e2d",
            "Task": "\u30b5\u30d6\u30a8\u30fc\u30b8\u30a7\u30f3\u30c8\u306b\u4f9d\u983c\u4e2d",
            "WebFetch": "\u30da\u30fc\u30b8\u3092\u53d6\u5f97\u4e2d",
            "WebSearch": "\u30a6\u30a7\u30d6\u3092\u691c\u7d22\u4e2d",
            "NotebookEdit": "\u30ce\u30fc\u30c8\u30d6\u30c3\u30af\u3092\u7de8\u96c6\u4e2d",
            "TodoWrite": "\u30ea\u30b9\u30c8\u3092\u6574\u7406\u4e2d",
        },
        "tool_generico": "%s \u3092\u4f7f\u7528\u4e2d",
        "ola": "\u3084\u3042\u3002\u305d\u3070\u306b\u3044\u308b\u3088\u3002",
        "com_tempo": "%s\uff08%s\uff09",
        "estimativa": "\u307e\u3060\u7d9a\u3044\u3066\u308b\u3002\u3042\u3068 %s \u304f\u3089\u3044\u304b\u306a\u3002",
        "decorrido": "\u3053\u308c\u3092 %s \u3084\u3063\u3066\u308b\u3002",
        "acabou": "\u5b8c\u4e86\uff01%s \u304b\u304b\u3063\u305f\u3002",
        "bg": "\u30d0\u30c3\u30af\u30b0\u30e9\u30a6\u30f3\u30c9\u3067\u5b9f\u884c\u4e2d\uff08%s\uff09\u3002",
        "perdido": "\u26a0 \u30bb\u30c3\u30b7\u30e7\u30f3\u7d42\u4e86 \u2014 \u30d0\u30c3\u30af\u30b0\u30e9\u30a6\u30f3\u30c9\u306e\u30bf\u30b9\u30af\u304c\u6b62\u307e\u3063\u305f\u3002",
        IDLE: [
            "\u5fc5\u8981\u306a\u3089\u3053\u3053\u306b\u3044\u308b\u3088\u3002",
            "\u4eca\u306f\u9759\u304b\u3060\u306d\u3002",
            "\u4ed5\u4e8b\u5f85\u3061\u3002",
            "\u597d\u304d\u306a\u3068\u3053\u308d\u306b\u30c9\u30e9\u30c3\u30b0\u3057\u3066\u3002",
            "\u53f3\u30af\u30ea\u30c3\u30af\u3067\u9ed9\u308b\u3088\u3002",
        ],
        THINKING: [
            "\u8003\u3048\u4e2d\u2026",
            "\u3061\u3087\u3063\u3068\u6574\u7406\u3055\u305b\u3066\u3002",
            "\u8a08\u753b\u3092\u7d44\u3093\u3067\u308b\u3002",
            "\u3053\u308c\u306f\u5c11\u3057\u304b\u304b\u308b\u304b\u3082\u3002",
        ],
        WORKING: [
            "\u307e\u3060\u534a\u5206\u304f\u3089\u3044\u3002",
            "\u3061\u3083\u3093\u3068\u52d5\u3044\u3066\u308b\u3088\u3002",
            "\u56fa\u307e\u3063\u3066\u306a\u3044\u3002\u672c\u5f53\u3060\u3088\u3002",
            "\u3053\u308c\u306f\u91cd\u3044\u3084\u3064\u3060\u306d\u3002",
            "\u304b\u304b\u308b\u3082\u306e\u306f\u304b\u304b\u308b\u3002",
        ],
        WAITING: [
            "\u3053\u3063\u3061\u306b\u6765\u3066\uff01",
            "\u5f85\u3063\u3066\u308b\u3088\u3002",
            "\u624b\u304c\u7a7a\u3044\u305f\u3089\u8fd4\u4e8b\u3057\u3066\u3002",
        ],
        DONE: [
            "\u7d42\u308f\u3063\u305f\uff01",
            "\u3067\u304d\u305f\u3088\u3002",
            "\u5168\u90e8\u7247\u4ed8\u3044\u305f\u3002",
            "\u4efb\u52d9\u5b8c\u4e86\u3002",
        ],
    },
    "ko": {
        "nome": "\ud55c\uad6d\uc5b4",
        "tools": {
            "Bash": "\uba85\ub839\uc744 \uc2e4\ud589\ud558\ub294 \uc911",
            "Read": "\ud30c\uc77c\uc744 \uc77d\ub294 \uc911",
            "Write": "\ud30c\uc77c\uc744 \uc4f0\ub294 \uc911",
            "Edit": "\ucf54\ub4dc\ub97c \uace0\uce58\ub294 \uc911",
            "MultiEdit": "\uc5ec\ub7ec \uacf3\uc744 \uace0\uce58\ub294 \uc911",
            "Glob": "\ud30c\uc77c\uc744 \ucc3e\ub294 \uc911",
            "Grep": "\ucf54\ub4dc\ub97c \ub4a4\uc9c0\ub294 \uc911",
            "Task": "\uc11c\ube0c\uc5d0\uc774\uc804\ud2b8\uc5d0 \ub118\uae30\ub294 \uc911",
            "WebFetch": "\ud398\uc774\uc9c0\ub97c \uac00\uc838\uc624\ub294 \uc911",
            "WebSearch": "\uc6f9\uc744 \uac80\uc0c9\ud558\ub294 \uc911",
            "NotebookEdit": "\ub178\ud2b8\ubd81\uc744 \uc190\ubcf4\ub294 \uc911",
            "TodoWrite": "\ud560 \uc77c \ubaa9\ub85d\uc744 \uc815\ub9ac\ud558\ub294 \uc911",
        },
        "tool_generico": "%s \uc0ac\uc6a9 \uc911",
        "ola": "\uc548\ub155. \uc606\uc5d0 \uc788\uc744\uac8c.",
        "com_tempo": "%s (%s)",
        "estimativa": "\uc544\uc9c1 \uc9c4\ud589 \uc911. %s \uc815\ub3c4 \ub0a8\uc740 \ub4ef.",
        "decorrido": "%s \uc9f8 \ubd99\uc7a1\uace0 \uc788\uc5b4.",
        "acabou": "\ub05d\ub0ac\uc5b4! %s \uac78\ub838\uc5b4.",
        "bg": "\uc5ec\uc804\ud788 \ubc31\uadf8\ub77c\uc6b4\ub4dc\uc5d0\uc11c \uc2e4\ud589 \uc911 (%s).",
        "perdido": "\u26a0 \uc138\uc158 \uc885\ub8cc \u2014 \ubc31\uadf8\ub77c\uc6b4\ub4dc \uc791\uc5c5\uc774 \uc911\ub2e8\ub410\uc5b4\uc694.",
        IDLE: [
            "\ud544\uc694\ud558\uba74 \uc5ec\uae30 \uc788\uc5b4.",
            "\uc9c0\uae08\uc740 \uc870\uc6a9\ud574.",
            "\uc77c\uac70\ub9ac \uae30\ub2e4\ub9ac\ub294 \uc911.",
            "\uc6d0\ud558\ub294 \uacf3\uc73c\ub85c \ub04c\uc5b4\ub2f9\uaca8.",
            "\uc624\ub978\ucabd \ud074\ub9ad\ud558\uba74 \uc785 \ub2eb\uc744\uac8c.",
        ],
        THINKING: [
            "\uc0dd\uac01 \uc911\u2026",
            "\uc7a0\uae50 \uc815\ub9ac\ud560\uac8c.",
            "\uacc4\ud68d\uc744 \uc9dc\ub294 \uc911.",
            "\uc880 \uac78\ub9b4 \uc218\ub3c4 \uc788\uc5b4.",
        ],
        WORKING: [
            "\uc544\uc9c1 \uc808\ubc18\ucbe4.",
            "\uc804\ubd80 \uc798 \ub3cc\uc544\uac00\ub294 \uc911.",
            "\uba48\ucd98 \uac70 \uc544\ub2c8\uc57c, \uc9c4\uc9dc\ub85c.",
            "\uc774\uac74 \uc880 \ubb35\uc9c1\ud558\ub124.",
            "\uac78\ub9b4 \ub9cc\ud07c \uac78\ub9b4 \uac70\uc57c.",
        ],
        WAITING: [
            "\uc5ec\uae30 \ub124\uac00 \ud544\uc694\ud574!",
            "\uae30\ub2e4\ub9ac\uace0 \uc788\uc5b4.",
            "\uc2dc\uac04 \ub420 \ub54c \ub2f5\ud574\uc918.",
        ],
        DONE: [
            "\ub05d!",
            "\ub2e4 \ub410\uc5b4.",
            "\uc804\ubd80 \uc815\ub9ac\ub410\uc5b4.",
            "\uc784\ubb34 \uc644\ub8cc.",
        ],
    },
}


# Ao fim de quanto tempo, sem UM UNICO sinal, deixamos de AFIRMAR que
# uma tarefa em segundo plano esta viva.
#
# Isto nao e o alarme por silencio que ja testamos e removemos: aquele
# GRITAVA a partir de uma suspeita, e enganava-se. Este apenas se cala.
# Passado este tempo o boneco deixa de dizer "ainda a correr", porque
# deixou de ter base para o afirmar, e volta ao estado normal. A
# pendencia em si nao desaparece: continua a contar para o alarme de
# SessionEnd e continua a poder ser fechada pelo menu.
#
# Ajusta se costumas correr tarefas muito longas em silencio.
BACKGROUND_SILENCIO_MAX = 60 * 60


def formatar_duracao(segundos):
    """12 -> '12s', 95 -> '1m35s', 3700 -> '1h01m40s'."""
    segundos = int(max(0, segundos))
    if segundos < 60:
        return "%ds" % segundos
    if segundos < 3600:
        return "%dm%02ds" % (segundos // 60, segundos % 60)
    return "%dh%02dm%02ds" % (
        segundos // 3600, (segundos % 3600) // 60, segundos % 60)


class BuddyState:
    """Máquina de estados alimentada pelos eventos dos hooks."""

    def __init__(self, now=None, idioma="en"):
        self.txt = IDIOMAS.get(idioma, IDIOMAS["en"])
        self.state = IDLE
        self.tool = None
        self.tool_desde = None
        self.tarefa_desde = None
        self.ultimo_evento = now if now is not None else time.time()
        self.ferramentas_usadas = 0
        self.duracao_ultima_tarefa = None
        self.historico_tarefas = []  # durações de tarefas anteriores, em segundos
        self.projeto = None  # nome da pasta do projecto mais recente
        self.sessoes = {}  # session_id -> {"label", "state", "projeto"}
        self.sessao_actual = None
        self.nome_sessao = None  # etiqueta da sessao mais recente a falar
        # Tarefas em segundo plano pendentes. Duas categorias, porque so
        # uma delas da para confirmar quando acaba:
        #   background_ids: ids que o Claude Code gere e nos avisa (via
        #     <task-notification>) quando terminam — confirmado com dados
        #     reais, ver encaixar() abaixo.
        #   background_sem_id: True se houver algo lancado com nohup/&
        #     que o Claude Code nunca sabe que existe, logo nunca nos
        #     avisa — so sai daqui pela sessao morrer ou por confirmares
        #     a mao (ver limpar_background).
        # id -> instante em que a vimos arrancar. Era um set; passou a
        # dicionario para sabermos ha quanto tempo cada uma esta calada.
        self.background_ids = {}
        self.background_sem_id = False
        self.background_sem_id_desde = None
        self.background_desde = None

    @property
    def background_pendente(self):
        """True se houver alguma tarefa em segundo plano ainda por
        confirmar como terminada, de qualquer uma das duas categorias."""
        return bool(self.background_ids) or self.background_sem_id

    def background_calado(self, now=None):
        """True se ha pendencias mas nenhuma delas deu sinal de vida ha
        mais do que BACKGROUND_SILENCIO_MAX.

        Existe porque a limpeza por id (ver encaixar) so funciona para
        tarefas que ACABAM BEM: essas o Claude Code anuncia. Uma tarefa
        que falha, e morta, ou expira pode nunca ser anunciada, ou ser
        anunciada com outro id — e o id original ficava preso para
        sempre, deixando o boneco azul e a contar indefinidamente,
        mesmo por cima de turnos novos que correram bem."""
        now = now if now is not None else time.time()
        marcos = list(self.background_ids.values())
        if self.background_sem_id and self.background_sem_id_desde is not None:
            marcos.append(self.background_sem_id_desde)
        if not marcos:
            return False
        return (now - max(marcos)) > BACKGROUND_SILENCIO_MAX

    def background_visivel(self, now=None):
        """True se devemos mesmo mostrar o estado BACKGROUND: ha algo
        pendente E ainda temos base para dizer que esta a correr."""
        return self.background_pendente and not self.background_calado(now)

    # ------------------------------------------------------------------
    def encaixar(self, evento, now=None):
        """Aplica um evento ao estado. `evento` é um dict vindo do hook."""
        now = now if now is not None else time.time()
        nome = evento.get("event") or evento.get("hook_event_name") or ""
        ts = evento.get("ts", now)
        self.ultimo_evento = ts
        if evento.get("cwd"):
            self.projeto = evento["cwd"]

        sessao = evento.get("session") or None
        if sessao:
            self.sessao_actual = sessao

        if nome in ("SessionStart",):
            self.state = IDLE
            self.tool = None

        elif nome == "UserPromptSubmit":
            self.state = THINKING
            self.tool = None
            self.tarefa_desde = ts
            self.ferramentas_usadas = 0
            # A pendencia de segundo plano NAO e limpa aqui de proposito.
            # Falar com o Claude Code (ate para perguntar "ainda esta a
            # correr?") nao faz a tarefa deixar de existir — limpa-la aqui
            # fazia o boneco ficar verde e depois cinzento a meio de um
            # scraper de uma hora. So a morte da sessao a limpa.

            notif = evento.get("tarefa_notificacao")
            if notif and notif.get("id") and notif["id"] not in self.background_ids:
                # Chegou o anuncio de uma tarefa que nao estavamos a
                # seguir. Isso e prova de que o Claude Code ESTA a
                # anunciar tarefas nesta sessao — logo, as nossas
                # pendencias mais antigas que esta, e que continuam sem
                # anuncio, muito provavelmente ja nao existem. Deixamos
                # de as seguir em vez de as arrastar para sempre.
                corte = ts - 1
                self.background_ids = {
                    k: v for k, v in self.background_ids.items() if v > corte
                }
            if notif and notif.get("id") in self.background_ids:
                # Confirmado com dados reais: o Claude Code avisa da
                # conclusao de uma tarefa que ele proprio geriu, injectando
                # esta notificacao como se fosse um pedido novo. Aqui SIM
                # ha prova real de fim, seja qual for a palavra em
                # "estado" (completed, failed, o que for) — a tarefa com
                # este id deixou de estar pendente.
                self.background_ids.pop(notif["id"], None)

            prompt = evento.get("prompt")
            if sessao and prompt:
                info = self.sessoes.setdefault(sessao, {"label": None, "state": self.state, "projeto": self.projeto})
                if info["label"] is None:
                    info["label"] = prompt.strip()[:40]
                if len(self.sessoes) > 50:
                    # tira a mais antiga, para nao crescer sem limite numa
                    # maquina ligada ha muitos dias
                    self.sessoes.pop(next(iter(self.sessoes)))

        elif nome == "PreToolUse":
            self.state = WORKING
            self.tool = evento.get("tool") or "algo"
            self.tool_desde = ts
            self.ferramentas_usadas += 1
            if self.tarefa_desde is None:
                self.tarefa_desde = ts

        elif nome == "PostToolUse":
            # continua a trabalhar, mas já não está dentro de uma ferramenta
            if self.state == WORKING:
                self.state = THINKING
            self.tool = None
            self.tool_desde = None
            if evento.get("background"):
                # o Bash lancou algo que fica a correr para alem deste turno
                id_tarefa = evento.get("background_id")
                if id_tarefa:
                    self.background_ids[id_tarefa] = ts
                else:
                    self.background_sem_id = True
                    self.background_sem_id_desde = ts

        elif nome == "Notification":
            self.state = WAITING
            self.tool = None

        elif nome in ("Stop", "SubagentStop"):
            if nome == "Stop":
                if self.background_desde is not None and not self.background_pendente:
                    # Este Stop fecha um episodio de segundo plano que
                    # acabou de ser confirmado (a notificacao chegou neste
                    # mesmo turno). A duracao que interessa e a do episodio
                    # inteiro, nao so deste ultimo turno curto — senao
                    # dizia "Levou 3s" para algo que correu 30 minutos.
                    self.duracao_ultima_tarefa = ts - self.background_desde
                    self.background_desde = None
                    if self.duracao_ultima_tarefa > 3:
                        self.historico_tarefas.append(self.duracao_ultima_tarefa)
                        self.historico_tarefas = self.historico_tarefas[-30:]
                elif self.tarefa_desde is not None:
                    self.duracao_ultima_tarefa = ts - self.tarefa_desde
                    if self.duracao_ultima_tarefa > 3:
                        self.historico_tarefas.append(self.duracao_ultima_tarefa)
                        self.historico_tarefas = self.historico_tarefas[-30:]
                if self.background_visivel(ts):
                    # o turno fechou mas ficou algo a correr la atras: nao
                    # e "terminado", e "a decorrer sem visibilidade".
                    # Se a pendencia ja esta calada ha demasiado tempo,
                    # cai no ramo de baixo: o turno que acabou de correr
                    # bem tem direito a mostrar-se, em vez de ficar
                    # mascarado por um azul que ja nao quer dizer nada.
                    self.state = BACKGROUND
                    if self.background_desde is None:
                        # o contador conta desde que a tarefa arrancou, nao
                        # desde o ultimo aviso de estado
                        self.background_desde = ts
                else:
                    self.state = DONE
                self.tool = None
                self.tarefa_desde = None

        elif nome == "SessionEnd":
            # O "reason" que o Claude Code manda e sempre "other", tanto
            # num fecho normal como numa morte a meio (confirmado em
            # testes reais), por isso nao da para distinguir por ai. O que
            # distingue e o ESTADO em que estavamos: se havia trabalho a
            # decorrer, ou algo lancado em segundo plano, esta sessao
            # levou esse trabalho com ela — e isso e que interessa avisar.
            if self.background_pendente or self.state in (THINKING, WORKING, BACKGROUND):
                self.state = LOST
            else:
                self.state = IDLE
            self.tool = None
            self.tarefa_desde = None
            self.background_ids.clear()
            self.background_sem_id = False
            self.background_sem_id_desde = None

        if sessao:
            # guarda o retrato mais recente desta sessao (estado + pasta),
            # para "ver outra sessao" poder mostrar como ela ficou da
            # ultima vez, mesmo que outra sessao fale entretanto
            info = self.sessoes.setdefault(sessao, {"label": None, "state": self.state, "projeto": self.projeto})
            info["state"] = self.state
            info["projeto"] = self.projeto
            if len(self.sessoes) > 50:
                self.sessoes.pop(next(iter(self.sessoes)))

        self.nome_sessao = self.sessoes.get(self.sessao_actual, {}).get("label") if self.sessao_actual else None
        return self.state

    # ------------------------------------------------------------------
    def limpar_background(self):
        """Marca a tarefa de segundo plano como terminada, a mao.

        Continua a ser preciso para o caso "sem id" (nohup/&): o Claude
        Code nunca sabe que essa tarefa existe, logo nunca manda a
        notificacao de conclusao para ela. Para tarefas que ELE gere (com
        id), a conclusao normalmente chega sozinha — ver encaixar() — mas
        este botao continua disponivel como escape manual em qualquer
        caso, por exemplo se a notificacao se perder por alguma razao."""
        self.background_ids.clear()
        self.background_sem_id = False
        self.background_sem_id_desde = None
        self.background_desde = None
        if self.state == BACKGROUND:
            self.state = IDLE
        return self.state

    def tick(self, now=None):
        """Transições que dependem só do tempo (ex: DONE volta a IDLE).

        BACKGROUND continua a NAO alarmar por tempo. Testamos alarmar
        quando o ScheduleWakeup falhava a hora prometida e deu falsos
        positivos — o Claude Code atrasa-se e continua vivo. O alarme so
        dispara com PROVA de morte (SessionEnd), nunca com suspeita.

        O que mudou e outra coisa: passado muito tempo sem qualquer
        sinal, o boneco deixa de AFIRMAR que a tarefa esta a correr.
        Calar-se sem base e barato; gritar sem base nao era."""
        now = now if now is not None else time.time()
        if self.state == DONE and now - self.ultimo_evento > 20:
            self.state = IDLE
        if self.state == BACKGROUND and self.background_calado(now):
            self.state = IDLE
        return self.state

    # ------------------------------------------------------------------
    def estimativa(self, now=None):
        """
        Palpite grosseiro de quanto falta, baseado na mediana das tarefas
        anteriores desta máquina. Devolve None quando não há base para palpitar.
        """
        now = now if now is not None else time.time()
        if self.state not in (THINKING, WORKING) or self.tarefa_desde is None:
            return None
        if len(self.historico_tarefas) < 3:
            return None
        ordenado = sorted(self.historico_tarefas)
        mediana = ordenado[len(ordenado) // 2]
        decorrido = now - self.tarefa_desde
        restante = mediana - decorrido
        if restante < 15:
            return None
        return restante

    # ------------------------------------------------------------------
    def falar(self, now=None, aleatorio=None):
        """Devolve a frase a mostrar no balão."""
        now = now if now is not None else time.time()
        rnd = aleatorio or random.choice
        t = self.txt

        if self.state == WORKING and self.tool:
            desc = t["tools"].get(self.tool, t["tool_generico"] % self.tool)
            decorrido = formatar_duracao(now - (self.tool_desde or now))
            return t["com_tempo"] % (desc[0].upper() + desc[1:], decorrido)

        if self.state == THINKING:
            est = self.estimativa(now)
            if est:
                return t["estimativa"] % formatar_duracao(est)
            if self.tarefa_desde and now - self.tarefa_desde > 30:
                return t["decorrido"] % formatar_duracao(now - self.tarefa_desde)
            return rnd(t[THINKING])

        if self.state == BACKGROUND:
            desde = self.background_desde
            if desde is None:
                desde = self.ultimo_evento if self.ultimo_evento is not None else now
            return t["bg"] % formatar_duracao(now - desde)

        if self.state == LOST:
            return t["perdido"]

        if self.state == DONE and self.duracao_ultima_tarefa:
            return t["acabou"] % formatar_duracao(self.duracao_ultima_tarefa)

        return rnd(t.get(self.state, t[IDLE]))


class EventTail:
    """Lê linhas novas do ficheiro de eventos sem reler o que já leu."""

    def __init__(self, caminho=EVENTS_FILE, recuperar_desde=None):
        self.caminho = caminho
        self.offset = None
        self.inode = None
        # Quando dado, na primeira leitura devolve tambem os eventos das
        # ultimas N segundos, em vez de saltar tudo. Serve para o ClodeBot
        # reconstruir o estado depois de ser reiniciado: sem isto, fechar
        # e reabrir fazia-o esquecer que havia uma tarefa a decorrer.
        self.recuperar_desde = recuperar_desde

    def _historico_recente(self, agora=None):
        """Le o ficheiro todo e devolve so os eventos suficientemente
        recentes para valer a pena reconstruir."""
        agora = agora if agora is not None else time.time()
        limite = agora - self.recuperar_desde
        recentes = []
        try:
            with open(self.caminho, "r", encoding="utf-8", errors="replace") as f:
                for linha in f:
                    linha = linha.strip()
                    if not linha:
                        continue
                    try:
                        ev = json.loads(linha)
                    except ValueError:
                        continue
                    if ev.get("ts", 0) >= limite:
                        recentes.append(ev)
        except OSError:
            return []
        return recentes

    def novas(self):
        try:
            st = os.stat(self.caminho)
        except OSError:
            return []

        # ficheiro rodado ou truncado
        if self.inode is not None and (st.st_ino != self.inode or st.st_size < (self.offset or 0)):
            self.offset = 0
        self.inode = st.st_ino

        if self.offset is None:
            # primeira leitura
            self.offset = st.st_size
            if self.recuperar_desde:
                return self._historico_recente()
            return []

        if st.st_size == self.offset:
            return []

        eventos = []
        with open(self.caminho, "r", encoding="utf-8", errors="replace") as f:
            f.seek(self.offset)
            bruto = f.read()
            self.offset = f.tell()

        for linha in bruto.splitlines():
            linha = linha.strip()
            if not linha:
                continue
            try:
                eventos.append(json.loads(linha))
            except ValueError:
                continue
        return eventos

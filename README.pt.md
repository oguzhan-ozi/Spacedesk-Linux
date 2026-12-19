# Spacedesk Linux

🌐 **Language / Dil / Langue / Idioma / Sprache / 语言 / 言語 / भाषा**: [English](README.md) | [Türkçe](README.tr.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt.md) | [Deutsch](README.de.md) | [中文](README.zh.md) | [日本語](README.ja.md) | [हिन्दी](README.hi.md)

Use seu telefone ou tablet Android como tela adicional no Linux. **Spacedesk Linux** é um servidor nativo em Python/GTK4 para o app gratuito **spacedesk** (visualizador) para Android. Ele cria um monitor virtual de verdade no GNOME (Wayland), então você pode arrastar janelas para o telefone ou tablet via Wi-Fi ou cabo USB.

> Projeto não oficial, sem vínculo com a datronicsoft nem endossado por ela. spacedesk é uma marca da datronicsoft. O protocolo foi obtido do driver para Windows para fins de interoperabilidade. Veja [`notes/protocol.md`](notes/protocol.md) (notas do protocolo).

<p align="center">
  <img src="docs/screenshot-main.png" width="300" alt="Janela principal do Spacedesk Linux: servidor, configurações da tela virtual">
  <img src="docs/screenshot-settings.png" width="300" alt="Janela principal do Spacedesk Linux: segurança, USB e configurações do aplicativo">
</p>

## Recursos

- Conexão Wi-Fi, verificada com um telefone e um tablet reais; o visualizador encontra o computador sozinho
- Modo cabo USB (Android Open Accessory), verificado com um telefone e um tablet reais. Não precisa de Wi-Fi.
- Vídeo H.264 com o codificador de hardware da NVIDIA (NVENC) ou OpenH264, com JPEG como alternativa
- Baixa latência: cada dispositivo recebe sua própria resolução e FPS, a qualidade se adapta à conexão e o decodificador é instruído a não acumular quadros
- Proteção por senha com criptografia TLS, compatível com o pedido de senha do visualizador
- Inversão de 180° para dispositivos usados de cabeça para baixo
- Funciona em segundo plano: fechar a janela mantém o servidor ligado, com ícone na bandeja e notificações
- Início ao entrar na sessão (em segundo plano, com o servidor ligado)
- 9 idiomas de interface (segue o idioma do sistema, selecionável no app)
- Pacotes: `.deb`, `.rpm` e AppImage

## Requisitos

- **GNOME no Wayland** (monitores virtuais do Mutter) e PipeWire
- Python 3, PyGObject, GTK 4 + libadwaita, Pillow
- GStreamer com os plugins base, good e PipeWire; gst-plugins-bad (e uma GPU NVIDIA ou OpenH264) para H.264
- O app **spacedesk** (visualizador) no telefone ou tablet ([Google Play](https://play.google.com/store/apps/details?id=ph.spacedesk.beta))

## Instalação

Baixe o pacote da sua distribuição na página de [Releases](https://github.com/oguzhan-ozi/Spacedesk-Linux/releases).

**Debian / Ubuntu / Mint**

```bash
sudo apt install ./spacedesk-linux_1.1.0_all.deb
```

**Fedora / openSUSE / RHEL**

```bash
sudo dnf install ./spacedesk-linux-1.1.0-1.noarch.rpm
```

**AppImage**

```bash
chmod +x Spacedesk-Linux-x86_64.AppImage
./Spacedesk-Linux-x86_64.AppImage   # usa python3, PyGObject, GTK 4, libadwaita, Pillow e GStreamer do sistema
```

**Arch Linux** (dependências para a AppImage ou o código-fonte)

```bash
sudo pacman -S python-gobject python-pillow gtk4 libadwaita gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugin-pipewire
```

**Executar a partir do código-fonte**

```bash
git clone https://github.com/oguzhan-ozi/Spacedesk-Linux.git && cd Spacedesk-Linux
bin/spacedesk-linux
```

## Uso

1. Abra o **Spacedesk Linux** pelo menu de aplicativos (ou execute `spacedesk-linux`) e ative a chave **Servidor**.
2. Abra o app **spacedesk** no telefone ou tablet, na mesma rede Wi-Fi. O computador aparece na lista: toque nele.
3. O monitor virtual é criado com a resolução do dispositivo. Posicione-o em Configurações do GNOME → Telas como qualquer outro monitor.

`spacedesk-linux --help` lista as opções do servidor sem janela, por exemplo `--usb`, `--password`, `--flip`.

## Modo cabo USB

1. Conecte o telefone com um cabo USB e escolha o modo USB **Transferência de arquivos**.
2. O telefone pede permissão para abrir o spacedesk: permita. A conexão começa sozinha.

Os pacotes `.deb` e `.rpm` instalam a permissão USB (regra udev) para você. Com a AppImage ou o código-fonte, clique uma vez em **Instalar** ao lado de *Permissão de acesso USB* e reconecte o cabo.

## Modo em segundo plano

*Continuar em segundo plano ao fechar a janela* vem ativado por padrão: fechar a janela mantém o servidor e as conexões. Reabra a janela pelo menu de aplicativos ou pelo ícone da bandeja (clique direito: Mostrar / Iniciar ou parar servidor / Sair). No GNOME o ícone precisa da extensão “AppIndicator and KStatusNotifierItem Support”. `spacedesk-linux --background` inicia sem janela e com o servidor ligado; *Iniciar automaticamente ao entrar na sessão* faz o mesmo a cada login.

## Firewall

O visualizador encontra o computador por UDP e conecta por TCP, ambos na porta `28252`. Libere-a, por exemplo com `ufw` (ajuste a sub-rede):

```bash
sudo ufw allow from 192.168.1.0/24 to any port 28252
```

Você também pode fazer isso pelo app: quando o ufw bloqueia a porta, aparece um botão **Abrir porta** (ele pede sua senha).

## Rotação

Para usar um dispositivo de cabeça para baixo, ative **Inverter (180°)** no app e deixe a orientação da tela em *Paisagem* nas Configurações do GNOME. A rotação de um monitor virtual feita pelo GNOME deixa pedaços de quadros anteriores na imagem (um problema do GNOME).

## Limitações

- Toque, caneta, mouse e teclado do dispositivo ainda não estão implementados (apenas imagem).
- Só o GNOME no Wayland é suportado (ainda não KDE Plasma nem compositores wlroots).
- Sem áudio; sem modo USB para iPhone/iPad; apenas rotação de 180° (sem retrato).
- Testado apenas com dispositivos Android.

## Licença

MIT, veja o arquivo `LICENSE`.

© 2026 [Oğuzhan Arslan](https://github.com/oguzhan-ozi)

# Firmware do teclado Aula F99 Pro — extração e análise

**Arquivo:** `capturas/F99Pro_firmware_V3.0.0.bin` (60 KB, imagem 8051 em claro).
**Data:** 2026-11-02. **Versão:** V3.0.0 (igual à reportada pelo cmd 0x82).

## Origem do firmware

O atualizador oficial `AULA-F99Pro_Firmware_Update.exe` (pasta "AULA Driver" no Drive do usuário; 3 cópias
idênticas, SHA-256 `ebc09db9...`; "Update Tool V2.0", compilado de `D:\MAO\ISP`) traz o firmware **embutido e
cifrado**:
- Blob de ~79 KB em `.rdata` (VA ~`0x58dc00`).
- **Cifra de bloco de 64 bits em modo ECB, proprietária** — assinatura ECB clara (bloco `50b596838f57678c`
  repetido 1196×); XOR não reverte; **nenhuma** constante de DES/TEA/AES/Blowfish no binário (tabela gerada em
  runtime).
- Grava por `HidD_SetFeature` (ISP), **somente pelo cabo**. Tem **anti-debug de kernel** (detecta o objeto de
  depuração; limpar `BeingDebugged` no PEB não basta).

## Como foi extraído (o que funcionou)

Não foi preciso quebrar a cifra: o Update Tool **decifra e envia em claro** pelo fio durante o flash.

1. Teclado no cabo. Captura USBPcap2 device 6 (teclado) com `capturar.ps1` (scratchpad), 75 s.
2. Durante a captura, abrir o Update Tool → ele grava (regravar o oficial é seguro, mas **reseta a config do
   teclado para o padrão**).
3. Firmware = **31 feature reports `SET_REPORT`** de 2050 B: `06 77` + 2048 B de dados (`06`=report ID,
   `0x77`=comando "escrever flash"). Campo tshark: `usb.data_fragment`.
4. Reconstrução: concatenar `payload[2:]` dos 31 chunks.

**Falharam:** dump de memória na tela "waiting" (não decifra ao abrir); debugger MITM em `HidD_SetFeature`
(anti-debug); dump de memória durante o flash (decifragem **em fluxo**, imagem completa nunca coexiste).

## Layout da imagem

- **Alinhamento:** a página do reset (0x0000) é gravada **por último** ("arma" o reset só no fim; `chunk0` e
  `chunk30` são a mesma página 0, diferindo só no byte 0: `00`→`02`). A imagem alinhada usa `chunk30` (reset armado)
  como página 0 + `chunk1..chunk29`.
- **App:** `0x0000`–`0xEFFF` (60 KB, capturado). **Bootloader:** `0xF000`–`0xFFFF` (4 KB, fica no chip, não
  capturado).
- **Tabela de vetores 8051** (0x0000): reset→`0x9c6c`, int0(0x03)→`0xa54a`, timer0(0x0b)→`0x10ea`,
  int1(0x13)→`0xef71`, timer1(0x1b)→`0xef77`, +(0x3b)→`0xacd4`.
- **Strings:** `BY Tech`, `Gaming Keyboard` (descritores USB, UTF-16); `AULA-F99Pro 3.0 / 5.0` @0xaf0c (nomes BT);
  curvas de brilho/gama RGB (@0x25f0, @0x2712, @0xc530...).

## Comandos reconhecidos pelo firmware

Validador de comando em `0x5b8b` (idioma `MOV A,R5; CJNE A,#cmd,+3; MOV R7,#01; RET`):

| cmd | função | observação |
|----|--------|-----------|
| 0x03 | remap de teclas | documentado (capturas) |
| 0x04 | gravar config (efeito/brilho/sono/debounce) | documentado |
| 0x06 | luz por tecla (cabo) | documentado |
| 0x07 | sono/ping | documentado |
| **0x01** | **???** | **não usado pelo software oficial** |
| **0x0b** | **???** | **não usado pelo software oficial** |
| **0x12** | **???** | **não usado pelo software oficial** |

Leituras (0x82 versão, 0x84 config, 0x8a cores) usam o bit 7 sobre o mesmo código de operação; tratadas noutro
ponto. O protocolo é de **dois bytes**: `R5` = comando principal, `R7` = subcomando.

### Análise dos comandos não documentados (0x01, 0x0b, 0x12)

Desmontados os sítios (disassembler 8051 em `scratchpad/d51.py`). Resultado honesto: **nenhum dos três mapeia para
um handler dedicado limpo** — são IDs que o validador aceita mas o software oficial nunca envia, e em boa parte
reaparecem como constantes internas:
- **0x01** — usado sobretudo como **subcomando** (`R7`) combinado com comandos conhecidos (ex.: `R7==2 && R5==1`);
  é um seletor de modo, não um recurso isolado.
- **0x0b** — também usado como **índice interno** (`0xa47c`: ajusta valor em XDATA `0x08c3` em ±2 conforme
  `R6 ∈ {0x0b, 0x11}`). Sem handler de recurso dedicado.
- **0x12** — `0x12` (=18) é o **limite de uma jump-table de 18 entradas** em `0x1ae9` (`JMP @A+DPTR`, sub-dispatcher);
  noutros pontos é valor de estado. Fraca evidência de recurso de usuário distinto.

**Conclusão:** provavelmente slots reservados/internos, não recursos escondidos prontos para uso. Determinar
comportamento exato exigiria rastrear o processador de report inteiro ou enviar os comandos ao teclado e observar
(arriscado para comandos desconhecidos — não feito).

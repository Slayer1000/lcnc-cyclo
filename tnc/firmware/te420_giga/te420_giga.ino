/*
 * Heidenhain TE 420 Matrixtastatur an Arduino Giga R1 (STM32H747) -> linuxcncTNC
 *
 * Der Giga meldet sich am PC als USB-Verbundgerät:
 *   1. USB-Tastatur (HID): Buchstaben, Ziffern, Satzzeichen, Leertaste, RET, Backspace,
 *      ENT/NO ENT/END/DEL und die Pfeiltasten. Funktioniert im ganzen Betriebssystem.
 *   2. USB-Seriell (CDC, /dev/ttyACM… bzw. /dev/tnc-tastatur): kurze Textmeldungen für die
 *      TNC-Funktionstasten, Betriebsarttasten und die Override-Potis. Nur linuxcncTNC liest sie.
 *
 * Protokoll (eine Zeile je Meldung, nur bei Änderung):
 *   D <name>     TNC-Taste gedrückt          U <name>   losgelassen
 *   d <name>     Tastatur-Taste gedrückt (nur Info, das Zeichen kam schon per HID)
 *   P <f> <s>    Override-Potis F% und S% in Prozent 0…150
 *   H            Lebenszeichen alle 1000 ms (nur wenn der PC die Schnittstelle offen hat)
 *   I <text>     Kennung, Antwort auf '?'
 * Befehle vom PC:  '?' Kennung + aktueller Zustand,  'S' aktueller Zustand
 *
 * Nichts blockiert: Scan jede Millisekunde, Entprellung je Taste (5 ms), mehrere Tasten
 * gleichzeitig, Senden nur wenn der PC die Schnittstelle geöffnet hat.
 *
 * Verdrahtung wie bisher: Zeilen (RL0…RL23) an 22…53 als Eingänge mit Pull-up, Spalten
 * (SL0…SL7) an 23…37. Nicht aktive Spalten sind hochohmig (kein Kurzschluss bei zwei Tasten
 * in einer Zeile). Potis an A0 (F%) und A1 (S%) – ACHTUNG: Der Giga verträgt an den
 * Analogeingängen nur 3,3 V, die Potis also an 3,3 V und GND, nicht an 5 V.
 *
 * Board: "Arduino Giga R1" (Arduino Mbed OS GIGA Boards). Bibliothek PluggableUSBHID ist im Core.
 */

#include <Arduino.h>
#include "PluggableUSBHID.h"
#include "USBKeyboard.h"
#include "USB/PluggableUSBSerial.h"  // _SerialUSB: connected() und send_nb() (nicht blockierend)

// ------------------------------------------------------------------ Einstellungen
#define LAYOUT_DE 1          // 1 = deutsche Tastaturbelegung am PC, 0 = US
#define UPPERCASE_DEFAULT 1  // Buchstaben ohne SHIFT groß (wie an der TNC), mit SHIFT klein
#define SCAN_US 1000         // Scanintervall
#define SETTLE_US 8          // Wartezeit nach Umschalten der Spalte
#define DEBOUNCE_MS 5
#define REPEAT_DELAY_MS 500  // Tastenwiederholung für Tastatur-Tasten
#define REPEAT_RATE_MS 60
#define PIN_FEED A0
#define PIN_SPINDLE A1
#define POT_MAX 150

static const uint8_t ROWS = 24, COLS = 8;
static const uint8_t row_pins[ROWS] = {22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 43,
                                       45, 47, 49, 50, 51, 52, 53, 39, 41, 44, 46, 48};
static const uint8_t col_pins[COLS] = {23, 25, 27, 29, 31, 33, 35, 37};

// HID-Usage-Codes
enum : uint8_t {
  U_ENTER = 0x28, U_ESC = 0x29, U_BACKSPACE = 0x2A, U_TAB = 0x2B, U_SPACE = 0x2C,
  U_DELETE = 0x4C, U_END = 0x4D, U_RIGHT = 0x4F, U_LEFT = 0x50, U_DOWN = 0x51, U_UP = 0x52,
};
enum : uint8_t { M_SHIFT = 0x02, M_ALTGR = 0x40 };

// Taste: name = Meldungsname; ch = Zeichen (über Layout an HID), oder usage/mod direkt;
// beides 0 -> nur Meldung an linuxcncTNC.
struct Key { const char *name; char ch; uint8_t usage; uint8_t mod; };
#define T(n) {n, 0, 0, 0}          // nur linuxcncTNC
#define CH(n, c) {n, c, 0, 0}      // Zeichen
#define HK(n, u, m) {n, 0, u, m}   // feste HID-Taste
#define NONE {nullptr, 0, 0, 0}

static const Key KEYS[ROWS][COLS] = {
  // Zeile 0…8: TNC-Tastenfeld (Namen wie im bisherigen Sketch, eindeutig gemacht)
  {HK("END", U_END, 0), T("+-"), CH("3", '3'), CH("6", '6'), CH("9", '9'), HK("ENT", U_ENTER, 0), T("HAND"), T("Lenkrad")},
  {T("Leer_neben_Lenkrad"), CH("0", '0'), CH("2", '2'), CH("5", '5'), CH("8", '8'), HK("NO_ENT", U_ENTER, M_SHIFT), T("Load_Hand"), T("HELP")},
  {T("Q_Num_Pad"), CH(".", '.'), CH("1", '1'), CH("4", '4'), CH("7", '7'), T("Zentrieren_Num_Pad"), T("Load_Einzelsatz"), T("RUN_Prog")},
  {T("Touch_Probe"), T("Achse_IV"), T("Achse_Z"), T("Achse_Y"), T("Achse_X"), HK("DEL", U_DELETE, 0), T("Load_Programm"), T("P_NUM_PAD")},
  {T("PGM_Call"), T("LBL_CALL"), T("STOP"), T("C"), T("CALC"), T("CE"), T("Load_Prog"), T("I_NUM_PAD")},
  {T("Leer_neben_Tool_Call"), T("LBL_SET"), T("MOD"), T("CC"), T("ERR"), HK("Kreuz_Links", U_LEFT, 0), HK("Kreuz_Unten", U_DOWN, 0), NONE},
  {T("Tool_Call"), T("CYCL_CALL"), T("RND"), T("CR"), T("Leer_neben_PGM"), T("GOTO"), NONE, NONE},
  {T("Tool_Def"), T("CYCL_DEF"), T("CT"), T("Linear"), T("PGM_MGT"), HK("Kreuz_Oben", U_UP, 0), HK("Kreuz_Rechts", U_RIGHT, 0), NONE},
  {T("APPR_DEP"), T("FK"), T("Leer_neben_FK"), T("CHF"), T("Achse_V"), T("leer_Num_PAD"), NONE, NONE},
  // Zeile 9…15: frei (Testmeldung mit Zeile/Spalte, falls doch eine Taste kommt)
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
  // Zeile 16…22: Schreibmaschinenfeld
  {CH("!", '!'), CH("#", '#'), CH("\"", '"'), CH("Q", 'Q'), HK("Shift", 0, M_SHIFT), CH("A", 'A'), HK("Space", U_SPACE, 0), CH("Z", 'Z')},
  {CH("$", '$'), CH("%", '%'), CH("W", 'W'), CH("E", 'E'), CH("S", 'S'), CH("D", 'D'), CH("X", 'X'), CH("C", 'C')},
  {CH("^", '^'), CH("&", '&'), CH("R", 'R'), CH("T", 'T'), CH("F", 'F'), CH("G", 'G'), CH("V", 'V'), CH("B", 'B')},
  {CH("*", '*'), CH("(", '('), CH("Y", 'Y'), CH("U", 'U'), CH("H", 'H'), CH("J", 'J'), CH("N", 'N'), CH("M", 'M')},
  {CH(")", ')'), CH("-", '-'), CH("I", 'I'), CH("O", 'O'), CH("K", 'K'), CH("L", 'L'), CH(",", ','), CH(".", '.')},
  {CH("+", '+'), CH("=", '='), CH("P", 'P'), CH("<", '<'), CH(";", ';'), CH(">", '>'), CH("?", '?'), CH("\\", '\\')},
  {HK("Back", U_BACKSPACE, 0), NONE, HK("RET", U_ENTER, 0), NONE, CH(":", ':'), NONE, HK("Space", U_SPACE, 0), NONE},
  {NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE},
};

USBKeyboard Keyboard(false);  // nicht blockierend verbinden

// ------------------------------------------------------------------ Layout
// Zeichen -> HID-Usage + Modifier; dead = Akzenttaste (danach Leertaste senden)
static bool char_usage(char c, uint8_t &u, uint8_t &m, bool &dead, bool shift_held) {
  m = 0; dead = false;
  if (c >= 'A' && c <= 'Z') {
    u = 0x04 + (c - 'A');
#if LAYOUT_DE
    if (c == 'Y') u = 0x1D; else if (c == 'Z') u = 0x1C;
#endif
    bool upper = UPPERCASE_DEFAULT ? !shift_held : shift_held;
    if (upper) m = M_SHIFT;
    return true;
  }
  if (c >= '1' && c <= '9') { u = 0x1E + (c - '1'); return true; }
  if (c == '0') { u = 0x27; return true; }
#if LAYOUT_DE
  switch (c) {
    case '!': u = 0x1E; m = M_SHIFT; return true;
    case '"': u = 0x1F; m = M_SHIFT; return true;
    case '$': u = 0x21; m = M_SHIFT; return true;
    case '%': u = 0x22; m = M_SHIFT; return true;
    case '&': u = 0x23; m = M_SHIFT; return true;
    case '(': u = 0x25; m = M_SHIFT; return true;
    case ')': u = 0x26; m = M_SHIFT; return true;
    case '=': u = 0x27; m = M_SHIFT; return true;
    case '?': u = 0x2D; m = M_SHIFT; return true;
    case '\\': u = 0x2D; m = M_ALTGR; return true;
    case '+': u = 0x30; return true;
    case '*': u = 0x30; m = M_SHIFT; return true;
    case '#': u = 0x32; return true;
    case '-': u = 0x38; return true;
    case '.': u = 0x37; return true;
    case ':': u = 0x37; m = M_SHIFT; return true;
    case ',': u = 0x36; return true;
    case ';': u = 0x36; m = M_SHIFT; return true;
    case '<': u = 0x64; return true;
    case '>': u = 0x64; m = M_SHIFT; return true;
    case '^': u = 0x35; dead = true; return true;
  }
#else
  switch (c) {
    case '!': u = 0x1E; m = M_SHIFT; return true;
    case '"': u = 0x34; m = M_SHIFT; return true;
    case '#': u = 0x20; m = M_SHIFT; return true;
    case '$': u = 0x21; m = M_SHIFT; return true;
    case '%': u = 0x22; m = M_SHIFT; return true;
    case '^': u = 0x23; m = M_SHIFT; return true;
    case '&': u = 0x24; m = M_SHIFT; return true;
    case '*': u = 0x25; m = M_SHIFT; return true;
    case '(': u = 0x26; m = M_SHIFT; return true;
    case ')': u = 0x27; m = M_SHIFT; return true;
    case '-': u = 0x2D; return true;
    case '=': u = 0x2E; return true;
    case '+': u = 0x2E; m = M_SHIFT; return true;
    case '\\': u = 0x31; return true;
    case ';': u = 0x33; return true;
    case ':': u = 0x33; m = M_SHIFT; return true;
    case ',': u = 0x36; return true;
    case '<': u = 0x36; m = M_SHIFT; return true;
    case '.': u = 0x37; return true;
    case '>': u = 0x37; m = M_SHIFT; return true;
    case '?': u = 0x38; m = M_SHIFT; return true;
  }
#endif
  return false;
}

// ------------------------------------------------------------------ Zustand
static uint8_t stable[ROWS][COLS];     // entprellter Zustand
static uint8_t counter[ROWS][COLS];    // Entprellzähler
static uint32_t pressed_at[ROWS][COLS], repeat_at[ROWS][COLS];
static bool shift_held = false;
static int pot_f = -1, pot_s = -1;
static float filt_f = -1, filt_s = -1;
static uint32_t last_scan = 0, last_beat = 0, last_pot = 0;

// PC hat die Schnittstelle geöffnet (DTR). Bewusst nicht "if (Serial)": das wartet je Aufruf 1 ms.
static bool host_open() { return _SerialUSB.connected(); }

static uint32_t dropped = 0;

// Sendepuffer: send_nb nimmt nur an, solange keine Übertragung läuft. Ohne eigenen Puffer gingen
// Zeilen verloren, die direkt hintereinander kommen (z. B. Kennung + Potiwerte). Der Puffer wird in
// loop() nach und nach geleert – nichts blockiert, bei vollem Puffer wird verworfen (Zähler).
static char txq[2048];
static uint16_t tx_head = 0, tx_tail = 0;

static void send_raw(const char *buf, size_t n) {
  if (!host_open()) return;
  for (size_t i = 0; i < n; i++) {
    uint16_t next = (tx_head + 1) % sizeof txq;
    if (next == tx_tail) { dropped++; return; }
    txq[tx_head] = buf[i];
    tx_head = next;
  }
}

static void flush_tx() {
  if (tx_head == tx_tail) return;
  if (!host_open()) { tx_tail = tx_head; return; }  // niemand liest: alte Meldungen verwerfen
  uint16_t end = tx_head > tx_tail ? tx_head : sizeof txq;  // zusammenhängendes Stück
  uint32_t actual = 0;
  _SerialUSB.send_nb((uint8_t *)&txq[tx_tail], end - tx_tail, &actual, true);
  tx_tail = (tx_tail + actual) % sizeof txq;
}

static void send_line(const char *a, const char *b = nullptr) {
  char buf[48];
  int n = b ? snprintf(buf, sizeof buf, "%s %s\n", a, b) : snprintf(buf, sizeof buf, "%s\n", a);
  if (n > 0) send_raw(buf, (size_t)min(n, (int)sizeof buf - 1));
}

static void send_pots() {
  if (pot_f < 0) return;
  char buf[24];
  int n = snprintf(buf, sizeof buf, "P %d %d\n", pot_f, pot_s);
  if (n > 0) send_raw(buf, (size_t)n);
}

static void hid_key(const Key &k) {
  uint8_t u = k.usage, m = k.mod;
  bool dead = false;
  if (k.ch) {
    if (!char_usage(k.ch, u, m, dead, shift_held)) return;
  } else if (u == 0) {
    return;  // reiner Modifier (SHIFT) – wirkt auf die nächsten Zeichen
  } else if (shift_held) {
    m |= M_SHIFT;
  }
  Keyboard.key_code_raw(u, m);
  if (dead) Keyboard.key_code_raw(U_SPACE, 0);  // ^ ist auf DE eine Akzenttaste
}

static bool is_hid(const Key &k) { return k.ch != 0 || k.usage != 0 || k.mod != 0; }

static void on_change(uint8_t r, uint8_t c, bool down) {
  const Key &k = KEYS[r][c];
  char tmp[16];
  const char *name = k.name;
  if (!name) { snprintf(tmp, sizeof tmp, "R%dC%d", r, c); name = tmp; }
  if (is_hid(k)) {
    if (k.mod == M_SHIFT && k.usage == 0) shift_held = down;
    if (down) {
      hid_key(k);
      pressed_at[r][c] = millis();
      repeat_at[r][c] = millis() + REPEAT_DELAY_MS;
    }
    send_line(down ? "d" : "u", name);
  } else {
    send_line(down ? "D" : "U", name);
  }
}

// ------------------------------------------------------------------ Scan
static void scan() {
  for (uint8_t c = 0; c < COLS; c++) {
    pinMode(col_pins[c], OUTPUT);
    digitalWrite(col_pins[c], LOW);
    delayMicroseconds(SETTLE_US);
    for (uint8_t r = 0; r < ROWS; r++) {
      uint8_t raw = digitalRead(row_pins[r]) == LOW;
      if (raw != stable[r][c]) {
        if (++counter[r][c] >= DEBOUNCE_MS) {
          stable[r][c] = raw;
          counter[r][c] = 0;
          on_change(r, c, raw);
        }
      } else {
        counter[r][c] = 0;
      }
    }
    pinMode(col_pins[c], INPUT);  // hochohmig
  }
  // Wiederholung gehaltener Tastatur-Tasten (Pfeile, Backspace, Zeichen)
  uint32_t now = millis();
  for (uint8_t r = 0; r < ROWS; r++)
    for (uint8_t c = 0; c < COLS; c++)
      if (stable[r][c] && (KEYS[r][c].ch || KEYS[r][c].usage)) {
        if ((int32_t)(now - repeat_at[r][c]) >= 0) {
          hid_key(KEYS[r][c]);
          repeat_at[r][c] = now + REPEAT_RATE_MS;
        }
      }
}

static void read_pots() {
  float f = analogRead(PIN_FEED) * (float)POT_MAX / 4095.0f;
  float s = analogRead(PIN_SPINDLE) * (float)POT_MAX / 4095.0f;
  filt_f = filt_f < 0 ? f : filt_f + 0.2f * (f - filt_f);
  filt_s = filt_s < 0 ? s : filt_s + 0.2f * (s - filt_s);
  // Hysterese: erst bei 0,7 % Abstand zum gemeldeten Wert umschalten
  int nf = pot_f, ns = pot_s;
  if (pot_f < 0 || fabsf(filt_f - pot_f) > 0.7f) nf = (int)lroundf(filt_f);
  if (pot_s < 0 || fabsf(filt_s - pot_s) > 0.7f) ns = (int)lroundf(filt_s);
  nf = constrain(nf, 0, POT_MAX);
  ns = constrain(ns, 0, POT_MAX);
  if (nf != pot_f || ns != pot_s) {
    pot_f = nf;
    pot_s = ns;
    send_pots();
  }
}

static void handle_host() {
  while (Serial.available() > 0) {
    int ch = Serial.read();
    if (ch == '?') { send_line("I", "TE420-GIGA 1"); send_pots(); }
    else if (ch == 'S') { send_pots(); }
  }
}

void setup() {
  for (uint8_t r = 0; r < ROWS; r++) pinMode(row_pins[r], INPUT_PULLUP);
  for (uint8_t c = 0; c < COLS; c++) pinMode(col_pins[c], INPUT);
  analogReadResolution(12);
  Serial.begin(115200);  // USB-CDC, Baudrate ohne Bedeutung
}

void loop() {
  uint32_t now_us = micros();
  if ((uint32_t)(now_us - last_scan) >= SCAN_US) {
    last_scan = now_us;
    scan();
  }
  uint32_t now = millis();
  if (now - last_pot >= 20) {
    last_pot = now;
    read_pots();
  }
  if (now - last_beat >= 1000) {
    last_beat = now;
    send_line("H");
  }
  handle_host();
  flush_tx();
}

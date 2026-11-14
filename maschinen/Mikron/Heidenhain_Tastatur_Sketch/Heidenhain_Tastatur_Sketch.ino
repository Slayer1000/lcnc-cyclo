#include <string>

using std::string;

// Pins für die Heidenhain-Matrix
#define RLS 24
#define SLS 8
uint32_t row_pins[RLS] = {22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 43, 45, 47, 49, 50, 51, 52, 53, 39, 41, 44, 46, 48};
uint32_t col_pins[SLS] = {23, 25, 27, 29, 31, 33, 35, 37};

// Poti Pins (Anschluss an A0 und A1)
#define PIN_FEED A0
#define PIN_SPINDLE A1

char* keys[RLS][SLS] = {
  {"END", "+-", "3", "6", "9","ENT","HAND","Lenkrad"},
  {"Leer_neben_Lenkrad", "0", "2", "5", "8","NO_ENT","Load_Hand","HELP"},
  {"Q_Num_Pad", ".", "1", "4", "5","Zentrieren_Num_Pad","Load_Einzelsatz","RUN_Prog"},
  {"Touch_Probe", "IV", "Z", "Y", "X","DEl_NUM_PAD","Load_Programm","P_NUM_PAD"},
  {"PGM_Call", "LBL_CALL", "STOP", "C", "CALC", "CE", "Load_Prog", "I_NUM_PAD"},
  {"Leer_neben_Tool_Call", "LBL_SET", "MOD", "CC", "ERR", "Kreuz_Links", "Kreuz_Unten", "48"},
  {"Tool_Call", "CYCL_CALL", "RND", "CR", "Leer_neben_PGM", "GOTO", "55", "56"},
  {"Tool_Def", "CYCL_DEF", "CT", "Linear", "PGM_MGT", "Kreuz_Oben", "Kreuz_Rechts", "64"},
  {"APPR_DEP", "FK", "Leer_neben_FK", "CHF", "Achse_V", "leer_Num_PAD", "71", "72"},
  {"73", "74", "75", "76", "77", "78", "79", "80"},
  {"81", "82", "83", "84", "85", "86", "87", "88"},
  {"89", "90", "91", "92", "93", "94", "95", "96"},
  {"97", "98", "99", "100", "101", "102", "103", "104"},
  {"105", "106", "107", "108", "109", "110", "111", "112"},
  {"113", "114", "115", "116", "117", "118", "119", "120"},
  {"121", "122", "123", "124", "125", "126", "127", "128"},
  {"!", "#", "Ausrufezeichen", "Q", "Shift", "A", "Space", "Z"},
  {"$", "%", "W", "E", "S", "D", "X", "C"},
  {"Dach", "&", "R", "T", "F", "G", "V", "B"},
  {"*", "(", "Y", "U", "H", "J", "N", "M"},
  {")", "-", "I", "O", "K", "L", ",", "."},
  {"+", "=", "P", "Pfeilnl", ";", "Pfeilnr", "?", "sond_backslash_und_anderer"},
  {"Back", "178", "RET", "180", ":", "182", "Space", "184"},
  {"185", "186", "187", "188", "189", "190", "191", "192"}
};

string lastKey = "";
int lastFeed = -1;
int lastSpindle = -1;
unsigned long lastPotiTime = 0;

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < RLS; i++) pinMode(row_pins[i], INPUT_PULLUP);
  for (int i = 0; i < SLS; i++) pinMode(col_pins[i], OUTPUT);
}

void loop() {
  // 1. Matrix Scan (Nicht-blockierend)
  string currentKey = "";
  for (int col = 0; col < SLS; col++) {
    digitalWrite(col_pins[col], LOW);
    for (int row = 0; row < RLS; row++) {
      if (digitalRead(row_pins[row]) == LOW) {
        currentKey = keys[row][col];
        break;
      }
    }
    digitalWrite(col_pins[col], HIGH);
    if (currentKey != "") break;
  }

  // Sende Taste nur bei Änderung (entlastet USB)
  if (currentKey != lastKey) {
    if (currentKey != "") {
      Serial.print("K:");
      Serial.println(currentKey.c_str());
      Serial.flush(); 
    }
    lastKey = currentKey;
    delay(30); // Entprellung
  }

  // 2. Potis (Hysterese verhindert USB-Spam)
  if (millis() - lastPotiTime > 60) {
    int f = map(analogRead(PIN_FEED), 0, 1023, 0, 120);
    int s = map(analogRead(PIN_SPINDLE), 0, 1023, 0, 120);
    
    if (abs(f - lastFeed) > 2 || abs(s - lastSpindle) > 2) {
      Serial.print("P:"); Serial.print(f);
      Serial.print(":"); Serial.println(s);
      lastFeed = f;
      lastSpindle = s;
    }
    lastPotiTime = millis();
  }
}
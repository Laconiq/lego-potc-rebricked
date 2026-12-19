// Player-visible texts of the mod, in every language of the game (the language columns of stuff/text/text.csv).
// A Tx takes the 13 languages in the order of Lang, then optionally the regional variants that word it differently:
// a missing variant shares its language's wording. A single string means the same word everywhere (Xbox, HD...).
// tools/test_texts.py checks every glyph against the game's own text in that language.
#pragma once
#include <windows.h>

enum Lang { EN, FR, DE, ES, IT, DA, RU, CS, PL, SV, NB, PT, NL, L_BASE, EN_US = L_BASE, FR_CA, ES_LA, L_COUNT };
// LanguageVal is a Windows LCID; same mapping as tools/guides.json. Unknown language: English.
static Lang LangOf(DWORD id) {
    switch (id & 0x3ff) {
    case 0x09: return id == 1033 || id == 4105 ? EN_US : EN;
    case 0x0c: return id == 3084 ? FR_CA : FR;
    case 0x07: return DE;
    case 0x0a: return id == 1034 || id == 3082 ? ES : ES_LA;
    case 0x10: return IT;
    case 0x06: return DA;
    case 0x19: return RU;
    case 0x05: return CS;
    case 0x15: return PL;
    case 0x1d: return SV;
    case 0x14: return NB;
    case 0x16: return PT;
    case 0x13: return NL;
    }
    return EN;
}
static Lang g_lang = EN;
struct Tx {
    const char *s[L_COUNT];
    template <class... A> constexpr Tx(const char *first, A... rest) : s{first, rest...} {
        static_assert(sizeof...(A) == 0 || (sizeof...(A) >= L_BASE - 1 && sizeof...(A) < L_COUNT), "a text needs all 13 languages");
        if (sizeof...(A) == 0) for (auto &x : s) x = first;
    }
    const char *In(Lang l) const {
        static const Lang base[] = {EN, FR, ES};
        return l >= L_BASE && !s[l] ? s[base[l - L_BASE]] : s[l];
    }
    const char *operator()() const { return In(g_lang); }
};

//                         en, fr, de, es, it, da, ru, cs, pl, sv, nb, pt-br, nl[, en-us, fr-ca, es-la]
// Menu frame
static constexpr Tx tCategory{"Category", "Catégorie", "Kategorie", "Categoría", "Categoria", "Kategori", "Категория", "Kategorie", "Kategoria",
                              "Kategori", "Kategori", "Categoria", "Categorie"};
static constexpr Tx tResetPage{"Reset this category", "Réinitialiser cette catégorie", "Diese Kategorie zurücksetzen", "Restablecer esta categoría",
                               "Ripristina questa categoria", "Nulstil denne kategori", "Сбросить эту категорию", "Obnovit tuto kategorii",
                               "Przywróć tę kategorię", "Återställ den här kategorin", "Tilbakestill denne kategorien", "Redefinir esta categoria",
                               "Deze categorie herstellen"};
static constexpr Tx tResetAll{"Reset all", "Tout réinitialiser", "Alles zurücksetzen", "Restablecer todo", "Ripristina tutto", "Nulstil alt",
                              "Сбросить все", "Obnovit vše", "Przywróć wszystko", "Återställ allt", "Tilbakestill alt", "Redefinir tudo", "Alles herstellen"};
static constexpr Tx tNextLaunch{" (at next launch)", " (au prochain lancement)", " (beim nächsten Start)", " (al próximo inicio)", " (al prossimo avvio)",
                                " (ved næste start)", " (при следующем запуске)", " (při příštím spuštění)", " (przy następnym uruchomieniu)",
                                " (vid nästa start)", " (ved neste oppstart)", " (no próximo início)", " (bij de volgende start)"};

// Categories
static constexpr Tx tGeneral{"General", "Général", "Allgemein", "General", "Generale", "Generelt", "Общие", "Obecné", "Ogólne", "Allmänt", "Generelt",
                             "Geral", "Algemeen"};
static constexpr Tx tScreen{"Screen", "Écran", "Bildschirm", "Pantalla", "Schermo", "Skærm", "Экран", "Obrazovka", "Ekran", "Skärm", "Skjerm", "Tela",
                            "Scherm"};
static constexpr Tx tShadows{"Shadows", "Ombres", "Schatten", "Sombras", "Ombre", "Skygger", "Тени", "Stíny", "Cienie", "Skuggor", "Skygger", "Sombras",
                             "Schaduwen"};
static constexpr Tx tLighting{"Lighting", "Lumière", "Beleuchtung", "Iluminación", "Illuminazione", "Belysning", "Освещение", "Osvětlení", "Oświetlenie",
                              "Belysning", "Belysning", "Iluminação", "Verlichting"};
static constexpr Tx tWater{"Water", "Eau", "Wasser", "Agua", "Acqua", "Vand", "Вода", "Voda", "Woda", "Vatten", "Vann", "Água", "Water"};
static constexpr Tx tColours{"Colours", "Couleurs", "Farben", "Colores", "Colori", "Farver", "Цвета", "Barvy", "Kolory", "Färger", "Farger", "Cores",
                             "Kleuren", "Colors"};
static constexpr Tx tDetail{"Detail", "Finesse", "Details", "Detalle", "Dettagli", "Detaljer", "Детализация", "Detaily", "Szczegóły", "Detaljer",
                            "Detaljer", "Detalhes", "Details"};
static constexpr Tx tController{"Controller", "Manette", "Controller", "Mando", "Controller", "Controller", "Геймпад", "Ovladač", "Kontroler",
                                "Handkontroll", "Håndkontroll", "Controle", "Controller", nullptr, nullptr, "Control"};
static constexpr Tx tHud{"HUD"};
static constexpr Tx tPlants{"Wind and plants", "Vent et végétation", "Wind und Pflanzen", "Viento y plantas", "Vento e piante", "Vind og planter",
                            "Ветер и растения", "Vítr a rostliny", "Wiatr i rośliny", "Vind och växter", "Vind og planter", "Vento e plantas",
                            "Wind en planten"};
static constexpr Tx tComfort{"Comfort", "Confort", "Komfort", "Comodidad", "Comodità", "Komfort", "Удобство", "Pohodlí", "Wygoda", "Bekvämlighet",
                             "Komfort", "Conforto", "Gemak"};

// Settings
static constexpr Tx tVersion{"Version", "Version", "Version", "Versión", "Versione", "Version", "Версия", "Verze", "Wersja", "Version", "Versjon",
                             "Versão", "Versie"};
static constexpr Tx tScale{"Internal resolution", "Résolution interne", "Interne Auflösung", "Resolución interna", "Risoluzione interna",
                           "Intern opløsning", "Внутреннее разрешение", "Vnitřní rozlišení", "Rozdzielczość wewnętrzna", "Intern upplösning",
                           "Intern oppløsning", "Resolução interna", "Interne resolutie"};
static constexpr Tx tShadowRes{"Shadow resolution", "Définition des ombres", "Schattenauflösung", "Resolución de sombras", "Risoluzione ombre",
                               "Skyggeopløsning", "Разрешение теней", "Rozlišení stínů", "Rozdzielczość cieni", "Skuggupplösning", "Skyggeoppløsning",
                               "Resolução das sombras", "Schaduwresolutie"};
static constexpr Tx tShadowSoft{"Shadow edges", "Bord des ombres", "Schattenränder", "Bordes de sombras", "Bordi delle ombre", "Skyggekanter",
                                "Края теней", "Okraje stínů", "Krawędzie cieni", "Skuggkanter", "Skyggekanter", "Bordas das sombras", "Schaduwranden"};
static constexpr Tx tAo{"Contact shadows", "Ombres de contact", "Kontaktschatten", "Sombras de contacto", "Ombre di contatto", "Kontaktskygger",
                        "Контактные тени", "Kontaktní stíny", "Cienie kontaktowe", "Kontaktskuggor", "Kontaktskygger", "Sombras de contato",
                        "Contactschaduwen"};
static constexpr Tx tReflections{"Reflections", "Reflets", "Spiegelungen", "Reflejos", "Riflessi", "Refleksioner", "Отражения", "Odrazy", "Odbicia",
                                 "Reflektioner", "Refleksjoner", "Reflexos", "Reflecties"};
static constexpr Tx tCaustics{"Underwater light", "Lumière au fond", "Licht unter Wasser", "Luz bajo el agua", "Luce sott'acqua", "Lys under vand",
                              "Свет под водой", "Světlo pod vodou", "Światło pod wodą", "Ljus under vattnet", "Lys under vann", "Luz subaquática",
                              "Licht onder water"};
static constexpr Tx tFoam{"Foam", "Écume", "Schaum", "Espuma", "Schiuma", "Skum", "Пена", "Pěna", "Piana", "Skum", "Skum", "Espuma", "Schuim"};
static constexpr Tx tPlastic{"Plastic gloss", "Vernis du plastique", "Kunststoffglanz", "Brillo del plástico", "Lucentezza della plastica",
                             "Plastikglans", "Блеск пластика", "Lesk plastu", "Połysk plastiku", "Plastglans", "Plastglans", "Brilho do plástico",
                             "Glans van plastic"};
static constexpr Tx tSaturation{"Saturation", "Saturation", "Sättigung", "Saturación", "Saturazione", "Mætning", "Насыщенность", "Sytost", "Nasycenie",
                                "Mättnad", "Metning", "Saturação", "Verzadiging"};
static constexpr Tx tContrast{"Contrast", "Contraste", "Kontrast", "Contraste", "Contrasto", "Kontrast", "Контрастность", "Kontrast", "Kontrast",
                              "Kontrast", "Kontrast", "Contraste", "Contrast"};
static constexpr Tx tBrightness{"Brightness", "Luminosité", "Helligkeit", "Luminosidad", "Luminosità", "Lysstyrke", "Яркость", "Jas", "Jasność",
                                "Ljusstyrka", "Lysstyrke", "Brilho", "Helderheid"};
static constexpr Tx tAa{"Edge smoothing", "Lissage des contours", "Kantenglättung", "Suavizado de bordes", "Smussatura dei bordi", "Kantudjævning",
                        "Сглаживание", "Vyhlazování hran", "Wygładzanie krawędzi", "Kantutjämning", "Kantutjevning", "Suavização de bordas",
                        "Randen verzachten"};
static constexpr Tx tSharpness{"Sharpness", "Netteté", "Schärfe", "Nitidez", "Nitidezza", "Skarphed", "Резкость", "Ostrost", "Ostrość", "Skärpa",
                               "Skarphet", "Nitidez", "Scherpte"};
static constexpr Tx tAniso{"Sharp textures at an angle", "Textures nettes de biais", "Scharfe Texturen im Winkel", "Texturas nítidas en ángulo",
                           "Texture nitide di sbieco", "Skarpe teksturer på skrå", "Резкие текстуры под углом", "Ostré textury pod úhlem",
                           "Ostre tekstury pod kątem", "Skarpa texturer i vinkel", "Skarpe teksturer på skrå", "Texturas nítidas em ângulo",
                           "Scherpe texturen onder een hoek"};
static constexpr Tx tInterface{"Interface", "Interface", "Oberfläche", "Interfaz", "Interfaccia", "Brugerflade", "Интерфейс", "Rozhraní", "Interfejs",
                               "Gränssnitt", "Grensesnitt", "Interface", "Interface"};
static constexpr Tx tIcons{"Controller icons", "Icônes de manette", "Controller-Symbole", "Iconos del mando", "Icone del controller",
                           "Controller-ikoner", "Значки геймпада", "Ikony ovladače", "Ikony kontrolera", "Handkontrollikoner", "Kontrollikoner",
                           "Ícones do controle", "Controllericonen", nullptr, nullptr, "Iconos del control"};
static constexpr Tx tDisplay{"Display", "Affichage", "Anzeige", "Visualización", "Visualizzazione", "Visning", "Режим экрана", "Zobrazení",
                             "Tryb wyświetlania", "Visning", "Visning", "Exibição", "Weergave"};
static constexpr Tx tFormat{"Window format", "Format de la fenêtre", "Fensterformat", "Formato de ventana", "Formato finestra", "Vinduesformat",
                            "Формат окна", "Formát okna", "Format okna", "Fönsterformat", "Vindusformat", "Formato da janela", "Vensterformaat"};
static constexpr Tx tCine{"Cutscenes", "Cinématiques", "Zwischensequenzen", "Cinemáticas", "Filmati", "Mellemsekvenser", "Заставки", "Animace",
                          "Przerywniki", "Mellansekvenser", "Mellomsekvenser", "Cinemáticas", "Tussenfilmpjes"};
static constexpr Tx tLogos{"Startup logos", "Logos au lancement", "Logos beim Start", "Logos al iniciar", "Loghi all'avvio", "Logoer ved start",
                           "Логотипы при запуске", "Loga při spuštění", "Logo przy uruchomieniu", "Logotyper vid start", "Logoer ved oppstart",
                           "Logotipos ao iniciar", "Logo's bij opstarten"};
static constexpr Tx tBackups{"Save backups", "Copies de la sauvegarde", "Sicherungskopien", "Copias de seguridad", "Copie di backup",
                             "Sikkerhedskopier", "Резервные копии", "Záložní kopie", "Kopie zapisu", "Säkerhetskopior", "Sikkerhetskopier",
                             "Cópias do salvamento", "Reservekopieën"};
static constexpr Tx tJoin{"Player 2 invitation", "Invitation du joueur 2", "Einladung für Spieler 2", "Invitación al jugador 2", "Invito al giocatore 2",
                          "Invitation til spiller 2", "Приглашение игрока 2", "Pozvánka pro hráče 2", "Zaproszenie gracza 2", "Inbjudan till spelare 2",
                          "Invitasjon til spiller 2", "Convite ao jogador 2", "Uitnodiging voor speler 2"};
static constexpr Tx tHudSize{"HUD size", "Taille du HUD", "HUD-Größe", "Tamaño del HUD", "Dimensione HUD", "HUD-størrelse", "Размер HUD", "Velikost HUD",
                             "Rozmiar HUD", "HUD-storlek", "HUD-størrelse", "Tamanho do HUD", "HUD-grootte"};
static constexpr Tx tHudAlpha{"HUD opacity", "Opacité du HUD", "HUD-Deckkraft", "Opacidad del HUD", "Opacità HUD", "HUD-opacitet", "Непрозрачность HUD",
                              "Neprůhlednost HUD", "Krycie HUD", "HUD-opacitet", "HUD-opasitet", "Opacidade do HUD", "HUD-dekking"};
static constexpr Tx tHudHide{"Show HUD", "Afficher le HUD", "HUD anzeigen", "Mostrar HUD", "Mostra HUD", "Vis HUD", "Показ HUD", "Zobrazit HUD",
                             "Pokaż HUD", "Visa HUD", "Vis HUD", "Mostrar HUD", "HUD tonen"};
static constexpr Tx tHudEdges{"HUD on wide screens", "HUD en écran large", "HUD bei Breitbild", "HUD en pantalla ancha", "HUD su schermi larghi",
                              "HUD på brede skærme", "HUD на широком экране", "HUD na širokých obrazovkách", "HUD na szerokim ekranie",
                              "HUD på breda skärmar", "HUD på brede skjermer", "HUD em telas largas", "HUD op brede schermen"};
static constexpr Tx tHints{"Hints", "Aides", "Hinweise", "Consejos", "Suggerimenti", "Tips", "Подсказки", "Nápovědy", "Podpowiedzi", "Tips", "Tips",
                           "Dicas", "Hints"};
static constexpr Tx tLightbar{"DualSense light", "Lumière de la DualSense", "DualSense-Licht", "Luz del DualSense", "Luce del DualSense", "DualSense-lys",
                              "Подсветка DualSense", "Světlo DualSense", "Światło DualSense", "DualSense-ljus", "DualSense-lys", "Luz do DualSense",
                              "DualSense-licht"};
static constexpr Tx tSunRays{"Sun rays", "Rayons de soleil", "Sonnenstrahlen", "Rayos de sol", "Raggi di sole", "Solstråler", "Солнечные лучи",
                             "Sluneční paprsky", "Promienie słońca", "Solstrålar", "Solstråler", "Raios de sol", "Zonnestralen"};
static constexpr Tx tTransmission{"Translucency (HD)", "Translucidité (HD)", "Lichtdurchlass (HD)", "Translucidez (HD)",
                                  "Traslucenza (HD)", "Lysgennemgang (HD)", "Просвечивание (HD)", "Průsvitnost (HD)", "Półprzezroczystość (HD)",
                                  "Ljusgenomsläpp (HD)", "Lysgjennomgang (HD)", "Translucidez (HD)", "Lichtdoorlaat (HD)"};
static constexpr Tx tWet{"Wet surfaces", "Surfaces mouillées", "Nasse Oberflächen", "Superficies mojadas", "Superfici bagnate", "Våde overflader",
                         "Мокрые поверхности", "Mokré povrchy", "Mokre powierzchnie", "Våta ytor", "Våte overflater", "Superfícies molhadas",
                         "Natte oppervlakken"};
static constexpr Tx tWind{"Wind (HD pack)", "Vent (pack HD)", "Wind (HD-Paket)", "Viento (pack HD)", "Vento (pacchetto HD)",
                          "Vind (HD-pakke)", "Ветер (HD-пакет)", "Vítr (HD balíček)", "Wiatr (pakiet HD)", "Vind (HD-paket)",
                          "Vind (HD-pakke)", "Vento (pacote HD)", "Wind (HD-pakket)"};
static constexpr Tx tParting{"Plants move aside (HD)", "Plantes écartées (HD)", "Pflanzen weichen aus (HD)", "Plantas que se apartan (HD)",
                             "Piante che si scostano (HD)", "Planter viger til side (HD)", "Растения расступаются (HD)",
                             "Rostliny se rozestupují (HD)", "Rośliny rozchylają się (HD)", "Växter viker undan (HD)",
                             "Planter viker unna (HD)", "Plantas se afastam (HD)", "Planten wijken uiteen (HD)"};
// The game's own effects, kept on the page
static constexpr Tx tBloom{"Bloom", "Halos lumineux", "Bloom", "Efecto bloom", "Effetto luce", "Bloom-effekt", "Размытие света", "Odlesky", "Poświata",
                           "Bloom-effekt", "Bloom-effekt", "Efeito bloom", "Bloom-effect"};
static constexpr Tx tDof{"Depth of field", "Flou de profondeur", "Tiefenschärfe", "Profundidad de campo", "Profondità di campo", "Dybdeskarphed",
                         "Глубина резкости", "Hloubka ostrosti", "Głębia ostrości", "Skärpedjup", "Dybdeskarphet", "Profundidade de campo",
                         "Scherptediepte"};
static constexpr Tx tMotionBlur{"Motion blur", "Flou de mouvement", "Bewegungsunschärfe", "Desenfoque de movimiento", "Sfocatura di movimento",
                                "Bevægelsessløring", "Размытие при движении", "Pohybové rozostření", "Rozmycie ruchu", "Rörelseoskärpa",
                                "Bevegelsesuskarphet", "Desfoque de movimento", "Bewegingsonscherpte"};

// Values
static constexpr Tx tClassic{"Classic", "Classique", "Klassisch", "Clásica", "Classica", "Klassisk", "Классика", "Klasická", "Klasyczna", "Klassisk",
                             "Klassisk", "Clássica", "Klassiek"};
static constexpr Tx tOff{"Off", "Non", "Aus", "No", "No", "Fra", "Выкл.", "Vyp.", "Wył.", "Av", "Av", "Desligado", "Uit"};
static constexpr Tx tLight{"Light", "Léger", "Leicht", "Suave", "Leggero", "Let", "Слабо", "Slabé", "Słabe", "Lätt", "Lett", "Leve", "Licht"};
static constexpr Tx tNormal{"Normal", "Normal", "Normal", "Normal", "Normale", "Normal", "Обычно", "Normální", "Normalne", "Normal", "Normal", "Normal",
                            "Normaal"};
static constexpr Tx tStrong{"Strong", "Fort", "Stark", "Intenso", "Forte", "Kraftig", "Сильно", "Silné", "Mocne", "Stark", "Sterk", "Forte", "Sterk"};
static constexpr Tx tNo{"No", "Non", "Nein", "No", "No", "Nej", "Нет", "Ne", "Nie", "Nej", "Nei", "Não", "Nee"};
static constexpr Tx tYes{"Yes", "Oui", "Ja", "Sí", "Sì", "Ja", "Да", "Ano", "Tak", "Ja", "Ja", "Sim", "Ja"};
static constexpr Tx tVerySharp{"Very sharp", "Très net", "Sehr scharf", "Muy nítidos", "Molto netti", "Meget skarpe", "Очень резкие", "Velmi ostré",
                               "Bardzo ostre", "Mycket skarpa", "Svært skarpe", "Muito nítidas", "Zeer scherp"};
static constexpr Tx tSharp{"Sharp", "Net", "Scharf", "Nítidos", "Netti", "Skarpe", "Резкие", "Ostré", "Ostre", "Skarpa", "Skarpe", "Nítidas", "Scherp"};
static constexpr Tx tSoft{"Soft", "Doux", "Weich", "Suaves", "Morbidi", "Bløde", "Мягкие", "Měkké", "Miękkie", "Mjuka", "Myke", "Suaves", "Zacht"};
static constexpr Tx tWaterOriginal{"Original", "Originale", "Original", "Original", "Originale", "Original", "Исходная", "Původní", "Oryginalna",
                                   "Original", "Original", "Original", "Origineel"};
static constexpr Tx tReworked{"Reworked", "Refaite", "Überarbeitet", "Renovada", "Rifatta", "Fornyet", "Новая", "Přepracovaná", "Odnowiona", "Omgjord",
                              "Fornyet", "Refeita", "Vernieuwd"};
static constexpr Tx tUiOriginal{"Original", "Origine", "Original", "Original", "Originale", "Original", "Исходный", "Původní", "Oryginalny", "Original",
                                "Original", "Original", "Origineel"};
static constexpr Tx tAuto{"Auto", "Auto", "Auto", "Auto", "Auto", "Auto", "Авто", "Auto", "Auto", "Auto", "Auto", "Auto", "Auto"};
static constexpr Tx tLampOriginal{"Original", "D'origine", "Original", "Original", "Originale", "Original", "Исходная", "Původní", "Oryginalne",
                                  "Original", "Original", "Original", "Origineel"};
static constexpr Tx tPlayerColour{"Player colour", "Couleur du joueur", "Spielerfarbe", "Color del jugador", "Colore del giocatore", "Spillerfarve",
                                  "Цвет игрока", "Barva hráče", "Kolor gracza", "Spelarfärg", "Spillerfarge", "Cor do jogador", "Spelerkleur",
                                  "Player color"};
static constexpr Tx tFullscreen{"Fullscreen", "Plein écran", "Vollbild", "Pantalla completa", "Schermo intero", "Fuld skærm", "Полный экран",
                                "Celá obrazovka", "Pełny ekran", "Helskärm", "Fullskjerm", "Tela cheia", "Volledig scherm"};
static constexpr Tx tWindowed{"Windowed", "Fenêtre", "Fenster", "Ventana", "Finestra", "Vindue", "Окно", "Okno", "Okno", "Fönster", "Vindu", "Janela",
                              "Venster"};
static constexpr Tx tFree{"Free", "Libre", "Frei", "Libre", "Libero", "Fri", "Свободный", "Volný", "Dowolny", "Fritt", "Fritt", "Livre", "Vrij"};
static constexpr Tx t16x9{"16:9", "16/9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9", "16:9"};
static constexpr Tx t21x9{"21:9", "21/9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9", "21:9"};
static constexpr Tx t32x9{"32:9", "32/9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9", "32:9"};
static constexpr Tx tWidescreen{"Widescreen", "Image large", "Breitbild", "Panorámica", "Panoramico", "Bredformat", "Широкий экран", "Širokoúhlé",
                                "Szeroki obraz", "Bredbild", "Bredformat", "Tela larga", "Breedbeeld"};
static constexpr Tx tBlackBars{"Black bars", "Bandes noires", "Schwarze Balken", "Franjas negras", "Bande nere", "Sorte bjælker", "Черные полосы",
                               "Černé pruhy", "Czarne pasy", "Svarta fält", "Svarte felt", "Faixas pretas", "Zwarte balken"};
static constexpr Tx tLevelStart{"At level start", "Au début du niveau", "Zu Levelbeginn", "Al empezar el nivel", "A inizio livello", "Ved banens start",
                                "В начале уровня", "Na začátku úrovně", "Na początku poziomu", "Vid banans start", "Ved starten av brettet",
                                "No início da fase", "Bij begin van level"};
static constexpr Tx tAlways{"Always", "Toujours", "Immer", "Siempre", "Sempre", "Altid", "Всегда", "Vždy", "Zawsze", "Alltid", "Alltid", "Sempre",
                            "Altijd"};
static constexpr Tx tOnChange{"When it changes", "Quand il change", "Bei Änderung", "Al cambiar", "Quando cambia", "Når det ændres", "При изменении",
                              "Při změně", "Przy zmianie", "Vid ändring", "Ved endring", "Quando muda", "Bij wijziging"};
static constexpr Tx tCentered{"Centred", "Au centre", "Mittig", "Centrado", "Al centro", "Centreret", "По центру", "Uprostřed", "Na środku", "Centrerad",
                              "Midtstilt", "Centralizado", "Gecentreerd", "Centered"};
static constexpr Tx tAtEdges{"At the edges", "Aux bords", "An den Rändern", "En los bordes", "Ai bordi", "I kanterne", "По краям", "Po okrajích",
                             "Przy krawędziach", "Vid kanterna", "Ved kantene", "Nas bordas", "Aan de randen"};

// Graphics presets, borderless window, frame rate
static constexpr Tx tFrameRate{"Frame rate", "Fréquence d'images", "Bildrate", "Fotogramas", "Fotogrammi", "Billedhastighed", "Частота кадров",
                               "Snímková frekvence", "Klatki na sekundę", "Bildfrekvens", "Bildefrekvens", "Taxa de quadros", "Beeldsnelheid"};
static constexpr Tx tPreset{"Graphics preset", "Profil graphique", "Grafikprofil", "Perfil gráfico", "Profilo grafico", "Grafikprofil", "Профиль графики",
                            "Profil grafiky", "Profil grafiki", "Grafikprofil", "Grafikkprofil", "Perfil gráfico", "Grafisch profiel"};
static constexpr Tx tFpsLimit{"Frame rate limit", "Limite d'images/s", "Bildratenlimit", "Límite de FPS", "Limite FPS", "FPS-grænse", "Ограничение FPS",
                              "Limit FPS", "Limit FPS", "FPS-gräns", "FPS-grense", "Limite de FPS", "FPS-limiet"};
static constexpr Tx tFpsCounter{"FPS counter", "Compteur d'images/s", "FPS-Anzeige", "Contador de FPS", "Contatore FPS", "FPS-tæller", "Счетчик FPS",
                                "Počítadlo FPS", "Licznik FPS", "FPS-räknare", "FPS-teller", "Contador de FPS", "FPS-teller"};
static constexpr Tx tCustom{"Custom", "Personnalisé", "Benutzerdefiniert", "Personalizado", "Personalizzato", "Brugerdefineret", "Свой", "Vlastní",
                            "Własny", "Anpassad", "Egendefinert", "Personalizado", "Aangepast"};
static constexpr Tx tPerformance{"Performance", "Performances", "Leistung", "Rendimiento", "Prestazioni", "Ydeevne", "Производительность", "Výkon",
                                 "Wydajność", "Prestanda", "Ytelse", "Desempenho", "Prestaties"};
static constexpr Tx tBalanced{"Balanced", "Équilibré", "Ausgewogen", "Equilibrado", "Bilanciato", "Balanceret", "Баланс", "Vyvážený", "Zrównoważony",
                              "Balanserad", "Balansert", "Equilibrado", "Gebalanceerd"};
static constexpr Tx tQuality{"Quality", "Qualité", "Qualität", "Calidad", "Qualità", "Kvalitet", "Качество", "Kvalita", "Jakość", "Kvalitet", "Kvalitet",
                             "Qualidade", "Kwaliteit"};
static constexpr Tx tUltra{"Ultra", "Ultra", "Ultra", "Ultra", "Ultra", "Ultra", "Ультра", "Ultra", "Ultra", "Ultra", "Ultra", "Ultra", "Ultra"};
static constexpr Tx tBorderless{"Borderless window", "Fenêtre sans bordure", "Randloses Fenster", "Ventana sin bordes", "Finestra senza bordi",
                                "Kantløst vindue", "Окно без рамки", "Okno bez okrajů", "Okno bez ramki", "Kantlöst fönster", "Rammeløst vindu",
                                "Janela sem bordas", "Randloos venster"};

// Comfort: the slow handheld motion of the camera at rest
static constexpr Tx tCameraSway{"Camera sway", "Flottement de la caméra", "Kameraschwanken", "Balanceo de la cámara", "Oscillazione telecamera",
                                "Svajende kamera", "Покачивание камеры", "Pohupování kamery", "Kołysanie kamery", "Gungande kamera", "Svaiende kamera",
                                "Balanço da câmera", "Deinende camera"};

// Photo mode (pause menu, then its own panel over the still scene)
static constexpr Tx tPhotoMode{"Photo mode", "Mode photo", "Fotomodus", "Modo foto", "Modalità foto", "Fototilstand", "Фоторежим", "Režim focení",
                               "Tryb fotograficzny", "Fotoläge", "Fotomodus", "Modo foto", "Fotomodus"};
static constexpr Tx tFilter{"Filter", "Filtre", "Filter", "Filtro", "Filtro", "Filter", "Фильтр", "Filtr", "Filtr", "Filter", "Filter", "Filtro", "Filter"};
static constexpr Tx tVignette{"Vignette", "Vignettage", "Vignette", "Viñeta", "Vignettatura", "Vignettering", "Виньетка", "Vinětace", "Winieta",
                              "Vinjettering", "Vignettering", "Vinheta", "Vignettering"};
static constexpr Tx tNoFilter{"None", "Aucun", "Keiner", "Ninguno", "Nessuno", "Intet", "Нет", "Žádný", "Brak", "Inget", "Ingen", "Nenhum", "Geen"};
static constexpr Tx tMono{"Black and white", "Noir et blanc", "Schwarzweiß", "Blanco y negro", "Bianco e nero", "Sort-hvid", "Черно-белый", "Černobílý",
                          "Czarno-biały", "Svartvitt", "Svart-hvitt", "Preto e branco", "Zwart-wit"};
static constexpr Tx tSepia{"Sepia", "Sépia", "Sepia", "Sepia", "Seppia", "Sepia", "Сепия", "Sépie", "Sepia", "Sepia", "Sepia", "Sépia", "Sepia"};
static constexpr Tx tWarm{"Warm", "Chaud", "Warm", "Cálido", "Caldo", "Varm", "Теплый", "Teplý", "Ciepły", "Varm", "Varm", "Quente", "Warm"};
static constexpr Tx tCool{"Cool", "Froid", "Kühl", "Frío", "Freddo", "Kold", "Холодный", "Studený", "Chłodny", "Kall", "Kald", "Frio", "Koel"};
static constexpr Tx tVivid{"Vivid", "Éclatant", "Lebhaft", "Vívido", "Vivace", "Levende", "Яркий", "Živý", "Żywy", "Livfull", "Levende", "Vívido",
                           "Levendig"};
static constexpr Tx tFaded{"Faded", "Délavé", "Verblasst", "Desvaído", "Sbiadito", "Falmet", "Выцветший", "Vybledlý", "Wyblakły", "Blekt", "Falmet",
                           "Desbotado", "Vervaagd"};
static constexpr Tx tTakePhoto{"Take photo", "Prendre la photo", "Foto aufnehmen", "Hacer foto", "Scatta foto", "Tag foto", "Сделать снимок", "Vyfotit",
                               "Zrób zdjęcie", "Ta foto", "Ta bilde", "Tirar foto", "Foto maken", nullptr, nullptr, "Tomar foto"};
static constexpr Tx tHideHelp{"Hide", "Masquer", "Ausblenden", "Ocultar", "Nascondi", "Skjul", "Скрыть", "Skrýt", "Ukryj", "Dölj", "Skjul", "Ocultar",
                              "Verbergen"};
static constexpr Tx tPhotoSaved{"Photo saved", "Photo enregistrée", "Foto gespeichert", "Foto guardada", "Foto salvata", "Foto gemt", "Снимок сохранен",
                                "Fotka uložena", "Zdjęcie zapisane", "Foto sparat", "Bilde lagret", "Foto salva", "Foto opgeslagen"};
static constexpr Tx tPhotoFailed{"Photo not saved", "Photo non enregistrée", "Foto nicht gespeichert", "No se pudo guardar la foto", "Foto non salvata",
                                 "Foto ikke gemt", "Снимок не сохранен", "Fotku nelze uložit", "Nie zapisano zdjęcia", "Fotot sparades inte",
                                 "Bildet ble ikke lagret", "Foto não salva", "Foto niet opgeslagen"};
// The folder as Windows Explorer names it in each language; the folder on disk keeps its English name.
static constexpr Tx tPictures{"Pictures", "Images", "Bilder", "Imágenes", "Immagini", "Billeder", "Изображения", "Obrázky", "Obrazy", "Bilder", "Bilder",
                              "Imagens", "Afbeeldingen"};
static constexpr Tx tKeyEnter{"Enter", "Entrée", "Eingabe", "Intro", "Invio", "Enter", "Enter", "Enter", "Enter", "Enter", "Enter", "Enter", "Enter"};
static constexpr Tx tKeyEsc{"Esc", "Échap", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc", "Esc"};
static constexpr Tx tCamera{"Camera", "Caméra", "Kamera", "Cámara", "Telecamera", "Kamera", "Камера", "Kamera", "Kamera", "Kamera", "Kamera",
                            "Câmera", "Camera"};
static constexpr Tx tHeight{"Height", "Hauteur", "Höhe", "Altura", "Altezza", "Højde", "Высота", "Výška", "Wysokość", "Höjd", "Høyde", "Altura",
                            "Hoogte"};
static constexpr Tx tResetCamera{"Reset", "Réinitialiser", "Zurücksetzen", "Restablecer", "Ripristina", "Nulstil", "Сбросить", "Obnovit", "Przywróć",
                                 "Återställ", "Tilbakestill", "Redefinir", "Herstellen"};
// The words of the game's own hints for the sticks
static constexpr Tx tSticks{"Sticks", "Sticks", "Sticks", "Sticks", "Levette", "Styrepinde", "Мини-джойстики", "Páčky", "Drążki", "Styrspakar",
                            "Styrespaker", "Analógicos", "Sticks", nullptr, nullptr, "Joysticks"};
static constexpr Tx tMouseRight{"Right mouse button", "Clic droit", "Rechte Maustaste", "Botón derecho del ratón", "Tasto destro del mouse",
                                "Højre museknap", "Правая кнопка мыши", "Pravé tlačítko myši", "Prawy przycisk myszy", "Höger musknapp",
                                "Høyre museknapp", "Botão direito do mouse", "Rechtermuisknop", nullptr, nullptr, "Botón derecho del mouse"};

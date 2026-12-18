# SPDX-License-Identifier: GPL-3.0-or-later
# Explicit install inventory for Apple Citrus libiconv at a1cf89163e2dba340bc9f075251f984446f89dd5.
# Only the csmapper and esdb trees are installed. Never scan the staged prefix.
_darling_runtime_dirs(system usr/share/i18n)

_darling_runtime_dirs(system usr/share/i18n/csmapper)
_darling_runtime_data(system usr/share/i18n/csmapper
    charset.pivot charset.pivot.pvdb mapper.dir mapper.dir.db)

_darling_runtime_dirs(system usr/share/i18n/csmapper/APPLE)
_darling_runtime_data(system usr/share/i18n/csmapper/APPLE
    ARABIC%UCS.mps CELTIC%UCS.mps CENTEURO%UCS.mps CROATIAN%UCS.mps CYRILLIC%UCS.mps
    DEVANAGA%UCS.mps DINGBATS%UCS.mps FARSI%UCS.mps GAELIC%UCS.mps GREEK%UCS.mps GUJARATI%UCS.mps
    GURMUKHI%UCS.mps HEBREW%UCS.mps ICELAND%UCS.mps INUIT%UCS.mps KEYBOARD%UCS.mps ROMAN%UCS.mps
    ROMANIAN%UCS.mps SYMBOL%UCS.mps THAI%UCS.mps TURKISH%UCS.mps UCS%ARABIC.mps UCS%CELTIC.mps
    UCS%CENTEURO.mps UCS%CROATIAN.mps UCS%CYRILLIC.mps UCS%DEVANAGA.mps UCS%DINGBATS.mps
    UCS%FARSI.mps UCS%GAELIC.mps UCS%GREEK.mps UCS%GUJARATI.mps UCS%GURMUKHI.mps UCS%HEBREW.mps
    UCS%ICELAND.mps UCS%INUIT.mps UCS%KEYBOARD.mps UCS%ROMAN.mps UCS%ROMANIAN.mps UCS%SYMBOL.mps
    UCS%THAI.mps UCS%TURKISH.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/AST)
_darling_runtime_data(system usr/share/i18n/csmapper/AST
    ARMSCII-7%UCS.mps ARMSCII-8%UCS.mps ARMSCII-8A%UCS.mps UCS%ARMSCII-7.mps UCS%ARMSCII-8.mps
    UCS%ARMSCII-8A.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/BIG5)
_darling_runtime_data(system usr/share/i18n/csmapper/BIG5
    Big5@1984%UCS.mps Big5EXT@2003%UCS.mps Big5EXT@E%UCS.mps Big5EXT@IBM%UCS.mps
    Big5EXT@Plus%UCS.mps Big5UDA%UCS.mps ETen%UCS@BMP.mps ETen%UCS@SIP.mps HKSCS%UCS@BMP.mps
    HKSCS%UCS@SIP.mps HKSCS@1999%UCS.mps HKSCS@2001%UCS@BMP.mps HKSCS@2001%UCS@SIP.mps
    UCS%Big5@1984.mps UCS%Big5EXT@2003.mps UCS%Big5EXT@E.mps UCS%Big5EXT@IBM.mps
    UCS%Big5EXT@Plus.mps UCS%Big5UDA.mps UCS%HKSCS@1999.mps UCS@BMP%ETen.mps UCS@BMP%HKSCS.mps
    UCS@BMP%HKSCS@2001.mps UCS@SIP%ETen.mps UCS@SIP%HKSCS.mps UCS@SIP%HKSCS@2001.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/CNS)
_darling_runtime_data(system usr/share/i18n/csmapper/CNS
    CNS11643-1%UCS.mps CNS11643-2%UCS.mps CNS11643-3%UCS@BMP.mps CNS11643-3%UCS@SIP.mps
    CNS11643-4%UCS@BMP.mps CNS11643-4%UCS@SIP.mps CNS11643-5%UCS@BMP.mps CNS11643-5%UCS@SIP.mps
    CNS11643-6%UCS@BMP.mps CNS11643-6%UCS@SIP.mps CNS11643-7%UCS@BMP.mps CNS11643-7%UCS@SIP.mps
    UCS%CNS11643-1.mps UCS%CNS11643-2.mps UCS@BMP%CNS11643-3.mps UCS@BMP%CNS11643-4.mps
    UCS@BMP%CNS11643-5.mps UCS@BMP%CNS11643-6.mps UCS@BMP%CNS11643-7.mps UCS@SIP%CNS11643-3.mps
    UCS@SIP%CNS11643-4.mps UCS@SIP%CNS11643-5.mps UCS@SIP%CNS11643-6.mps UCS@SIP%CNS11643-7.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/CP)
_darling_runtime_data(system usr/share/i18n/csmapper/CP
    CP037%UCS.mps CP038%UCS.mps CP10000%UCS.mps CP10006%UCS.mps CP10007%UCS.mps CP10029%UCS.mps
    CP1006%UCS.mps CP10079%UCS.mps CP10081%UCS.mps CP1026%UCS.mps CP1046%UCS.mps CP1124%UCS.mps
    CP1125%UCS.mps CP1129%UCS.mps CP1131%UCS.mps CP1133%UCS.mps CP1161%UCS.mps CP1162%UCS.mps
    CP1163%UCS.mps CP1250%UCS.mps CP1251%UCS.mps CP1252%UCS.mps CP1253%UCS.mps CP1254%UCS.mps
    CP1255%UCS.mps CP1256%UCS.mps CP1257%UCS.mps CP1258%UCS.mps CP273%UCS.mps CP274%UCS.mps
    CP275%UCS.mps CP277%UCS.mps CP278%UCS.mps CP280%UCS.mps CP281%UCS.mps CP284%UCS.mps
    CP285%UCS.mps CP290%UCS.mps CP297%UCS.mps CP420%UCS.mps CP423%UCS.mps CP424%UCS.mps
    CP437%UCS.mps CP500%UCS.mps CP737%UCS.mps CP775%UCS.mps CP850%UCS.mps CP851%UCS.mps
    CP852%UCS.mps CP853%UCS.mps CP855%UCS.mps CP856%UCS.mps CP857%UCS.mps CP858%UCS.mps
    CP860%UCS.mps CP861%UCS.mps CP862%UCS.mps CP863%UCS.mps CP864%UCS.mps CP865%UCS.mps
    CP866%UCS.mps CP868%UCS.mps CP869%UCS.mps CP870%UCS.mps CP871%UCS.mps CP874%UCS.mps
    CP875%UCS.mps CP880%UCS.mps CP891%UCS.mps CP903%UCS.mps CP904%UCS.mps CP905%UCS.mps
    CP918%UCS.mps CP922%UCS.mps CP932UDA%UCS.mps CP932VDC@IBM%UCS.mps CP932VDC@NEC_IBM%UCS.mps
    CP936EXT%UCS.mps CP942EXT%UCS.mps CP949EXT%UCS.mps CP950%UCS.mps UCS%CP037.mps UCS%CP038.mps
    UCS%CP10000.mps UCS%CP10006.mps UCS%CP10007.mps UCS%CP10029.mps UCS%CP1006.mps UCS%CP10079.mps
    UCS%CP10081.mps UCS%CP1026.mps UCS%CP1046.mps UCS%CP1124.mps UCS%CP1125.mps UCS%CP1129.mps
    UCS%CP1131.mps UCS%CP1133.mps UCS%CP1161.mps UCS%CP1162.mps UCS%CP1163.mps UCS%CP1250.mps
    UCS%CP1251.mps UCS%CP1252.mps UCS%CP1253.mps UCS%CP1254.mps UCS%CP1255.mps UCS%CP1256.mps
    UCS%CP1257.mps UCS%CP1258.mps UCS%CP273.mps UCS%CP274.mps UCS%CP275.mps UCS%CP277.mps
    UCS%CP278.mps UCS%CP280.mps UCS%CP281.mps UCS%CP284.mps UCS%CP285.mps UCS%CP290.mps
    UCS%CP297.mps UCS%CP420.mps UCS%CP423.mps UCS%CP424.mps UCS%CP437.mps UCS%CP500.mps
    UCS%CP737.mps UCS%CP775.mps UCS%CP850.mps UCS%CP851.mps UCS%CP852.mps UCS%CP853.mps
    UCS%CP855.mps UCS%CP856.mps UCS%CP857.mps UCS%CP858.mps UCS%CP860.mps UCS%CP861.mps
    UCS%CP862.mps UCS%CP863.mps UCS%CP864.mps UCS%CP865.mps UCS%CP866.mps UCS%CP868.mps
    UCS%CP869.mps UCS%CP870.mps UCS%CP871.mps UCS%CP874.mps UCS%CP875.mps UCS%CP880.mps
    UCS%CP891.mps UCS%CP903.mps UCS%CP904.mps UCS%CP905.mps UCS%CP918.mps UCS%CP922.mps
    UCS%CP932UDA.mps UCS%CP932VDC@IBM.mps UCS%CP932VDC@NEC_IBM.mps UCS%CP936EXT.mps UCS%CP942EXT.mps
    UCS%CP949EXT.mps UCS%CP950.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/EBCDIC)
_darling_runtime_data(system usr/share/i18n/csmapper/EBCDIC
    EBCDIC-AT-DE%UCS.mps EBCDIC-AT-DE-A%UCS.mps EBCDIC-CA-FR%UCS.mps EBCDIC-DK-NO%UCS.mps
    EBCDIC-DK-NO-A%UCS.mps EBCDIC-ES%UCS.mps EBCDIC-ES-A%UCS.mps EBCDIC-ES-S%UCS.mps
    EBCDIC-FI-SE%UCS.mps EBCDIC-FI-SE-A%UCS.mps EBCDIC-FR%UCS.mps EBCDIC-IT%UCS.mps
    EBCDIC-PT%UCS.mps EBCDIC-UK%UCS.mps UCS%EBCDIC-AT-DE-A.mps UCS%EBCDIC-AT-DE.mps
    UCS%EBCDIC-CA-FR.mps UCS%EBCDIC-DK-NO-A.mps UCS%EBCDIC-DK-NO.mps UCS%EBCDIC-ES-A.mps
    UCS%EBCDIC-ES-S.mps UCS%EBCDIC-ES.mps UCS%EBCDIC-FI-SE-A.mps UCS%EBCDIC-FI-SE.mps
    UCS%EBCDIC-FR.mps UCS%EBCDIC-IT.mps UCS%EBCDIC-PT.mps UCS%EBCDIC-UK.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/GB)
_darling_runtime_data(system usr/share/i18n/csmapper/GB
    GB12345%UCS.mps GB18030%UCS@BMP.mps GB2312%UCS.mps GB2312EXT%UCS.mps GB2312GBK%UCS.mps
    GB2312UDA1%UCS.mps GB2312UDA2%UCS.mps GBKEXT%UCS.mps GBKUDA%UCS.mps ISO-IR-165EXT%UCS.mps
    UCS%GB12345.mps UCS%GB2312.mps UCS%GB2312EXT.mps UCS%GB2312UDA1.mps UCS%GB2312UDA2.mps
    UCS%GBKEXT.mps UCS%GBKUDA.mps UCS%ISO-IR-165EXT.mps UCS@BMP%GB18030.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/GEORGIAN)
_darling_runtime_data(system usr/share/i18n/csmapper/GEORGIAN
    GEORGIAN-ACADEMY%UCS.mps GEORGIAN-ACADEMY@OldCapital%UCS.mps GEORGIAN-PS%UCS.mps
    GEORGIAN-PS@OldCapital%UCS.mps UCS%GEORGIAN-ACADEMY.mps UCS%GEORGIAN-ACADEMY@OldCapital.mps
    UCS%GEORGIAN-PS.mps UCS%GEORGIAN-PS@OldCapital.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/ISO-8859)
_darling_runtime_data(system usr/share/i18n/csmapper/ISO-8859
    ISO-8859-10%UCS.mps ISO-8859-11%UCS.mps ISO-8859-13%UCS.mps ISO-8859-14%UCS.mps
    ISO-8859-15%UCS.mps ISO-8859-16%UCS.mps ISO-8859-2%UCS.mps ISO-8859-3%UCS.mps ISO-8859-4%UCS.mps
    ISO-8859-5%UCS.mps ISO-8859-6%UCS.mps ISO-8859-7%UCS.mps ISO-8859-8%UCS.mps ISO-8859-9%UCS.mps
    UCS%ISO-8859-1.mps UCS%ISO-8859-10.mps UCS%ISO-8859-11.mps UCS%ISO-8859-13.mps
    UCS%ISO-8859-14.mps UCS%ISO-8859-15.mps UCS%ISO-8859-16.mps UCS%ISO-8859-2.mps
    UCS%ISO-8859-3.mps UCS%ISO-8859-4.mps UCS%ISO-8859-5.mps UCS%ISO-8859-6.mps UCS%ISO-8859-7.mps
    UCS%ISO-8859-8.mps UCS%ISO-8859-9.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/ISO646)
_darling_runtime_data(system usr/share/i18n/csmapper/ISO646
    ISO646-BASIC@1983%UCS.646 ISO646-CA%UCS.646 ISO646-CA2%UCS.646 ISO646-CN%UCS.646
    ISO646-CU%UCS.646 ISO646-DE%UCS.646 ISO646-DK%UCS.646 ISO646-ES%UCS.646 ISO646-ES2%UCS.646
    ISO646-FI%UCS.646 ISO646-FR%UCS.646 ISO646-FR1%UCS.646 ISO646-GB%UCS.646 ISO646-HU%UCS.646
    ISO646-IRV@1983%UCS.646 ISO646-IT%UCS.646 ISO646-JP%UCS.646 ISO646-JP-OCR-B%UCS.646
    ISO646-KR%UCS.646 ISO646-NO%UCS.646 ISO646-NO2%UCS.646 ISO646-PT%UCS.646 ISO646-PT2%UCS.646
    ISO646-SE%UCS.646 ISO646-SE2%UCS.646 ISO646-US%UCS.646 ISO646-YU%UCS.646 UCS%ISO646.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/JIS)
_darling_runtime_data(system usr/share/i18n/csmapper/JIS
    JISX0201-KANA%UCS.mps JISX0208@1978%UCS.mps JISX0208@1990%UCS.mps JISX0208@MS%UCS.mps
    JISX0208UDC%UCS.mps JISX0208VDC@NEC%UCS.mps JISX0212%UCS.mps JISX0212@MS%UCS.mps
    JISX0212UDC%UCS.mps JISX0212VDC@IBM%UCS.mps JISX0213-1%UCS@BMP.mps JISX0213-1%UCS@SIP.mps
    JISX0213-2%UCS@BMP.mps JISX0213-2%UCS@SIP.mps UCS%JISX0201-KANA.mps UCS%JISX0208@1978.mps
    UCS%JISX0208@1990.mps UCS%JISX0208@MS.mps UCS%JISX0208UDC.mps UCS%JISX0208VDC@NEC.mps
    UCS%JISX0212.mps UCS%JISX0212@MS.mps UCS%JISX0212UDC.mps UCS%JISX0212VDC@IBM.mps
    UCS@BMP%JISX0213-1.mps UCS@BMP%JISX0213-2.mps UCS@SIP%JISX0213-1.mps UCS@SIP%JISX0213-2.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/KAZAKH)
_darling_runtime_data(system usr/share/i18n/csmapper/KAZAKH
    KZ1048%UCS.mps PTCP154%UCS.mps UCS%KZ1048.mps UCS%PTCP154.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/KOI)
_darling_runtime_data(system usr/share/i18n/csmapper/KOI
    GOST19768-74%UCS.mps ISO-5427%UCS.mps KOI7%UCS.mps KOI8%UCS.mps KOI8-C%UCS.mps
    KOI8-CyrillicOld%UCS.mps KOI8-E%UCS.mps KOI8-R%UCS.mps KOI8-RU%UCS.mps KOI8-T%UCS.mps
    KOI8-U%UCS.mps UCS%GOST19768-74.mps UCS%ISO-5427.mps UCS%KOI7.mps UCS%KOI8-C.mps
    UCS%KOI8-CyrillicOld.mps UCS%KOI8-E.mps UCS%KOI8-R.mps UCS%KOI8-RU.mps UCS%KOI8-T.mps
    UCS%KOI8-U.mps UCS%KOI8.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/KS)
_darling_runtime_data(system usr/share/i18n/csmapper/KS
    JOHAB%UCS.mps KSC5601HANGUL%UCS.mps KSC5601HANJA%UCS.mps UCS%JOHAB.mps UCS%KSC5601HANGUL.mps
    UCS%KSC5601HANJA.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/MISC)
_darling_runtime_data(system usr/share/i18n/csmapper/MISC
    ATARIST%UCS.mps DECMCS%UCS.mps HP-ROMAN8%UCS.mps MULELAO-1%UCS.mps NEXTSTEP%UCS.mps
    RISCOS-LATIN1%UCS.mps TDS565%UCS.mps UCS%ATARIST.mps UCS%DECMCS.mps UCS%HP-ROMAN8.mps
    UCS%MULELAO-1.mps UCS%NEXTSTEP.mps UCS%RISCOS-LATIN1.mps UCS%TDS565.mps)

_darling_runtime_dirs(system usr/share/i18n/csmapper/TCVN)
_darling_runtime_data(system usr/share/i18n/csmapper/TCVN
    TCVN5712-1%UCS.mps UCS%TCVN5712-1.mps UCS%VISCII.mps VISCII%UCS.mps)

_darling_runtime_dirs(system usr/share/i18n/esdb)
_darling_runtime_data(system usr/share/i18n/esdb
    esdb.alias esdb.alias.db esdb.dir esdb.dir.db)

_darling_runtime_dirs(system usr/share/i18n/esdb/APPLE)
_darling_runtime_data(system usr/share/i18n/esdb/APPLE
    MACARABIC.esdb MACCELTIC.esdb MACCENTEURO.esdb MACCROATIAN.esdb MACCYRILLIC.esdb
    MACDEVANAGA.esdb MACDINGBATS.esdb MACFARSI.esdb MACGAELIC.esdb MACGREEK.esdb MACGUJARATI.esdb
    MACGURMUKHI.esdb MACHEBREW.esdb MACICELAND.esdb MACINUIT.esdb MACKEYBOARD.esdb MACROMAN.esdb
    MACROMANIAN.esdb MACSYMBOL.esdb MACTHAI.esdb MACTURKISH.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/AST)
_darling_runtime_data(system usr/share/i18n/esdb/AST
    ARMSCII-7.esdb ARMSCII-8.esdb ARMSCII-8A.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/BIG5)
_darling_runtime_data(system usr/share/i18n/esdb/BIG5
    Big5-2003.esdb Big5-E.esdb Big5-ETen.esdb Big5-HKSCS.esdb Big5-HKSCS@1999.esdb
    Big5-HKSCS@2001.esdb Big5-IBM.esdb Big5-Plus.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/CP)
_darling_runtime_data(system usr/share/i18n/esdb/CP
    CP037.esdb CP038.esdb CP10000.esdb CP10006.esdb CP10007.esdb CP10029.esdb CP1006.esdb
    CP10079.esdb CP10081.esdb CP1026.esdb CP1046.esdb CP1124.esdb CP1125.esdb CP1129.esdb
    CP1131.esdb CP1133.esdb CP1161.esdb CP1162.esdb CP1163.esdb CP1250.esdb CP1251.esdb CP1252.esdb
    CP1253.esdb CP1254.esdb CP1255.esdb CP1256.esdb CP1257.esdb CP1258.esdb CP273.esdb CP274.esdb
    CP275.esdb CP277.esdb CP278.esdb CP280.esdb CP281.esdb CP284.esdb CP285.esdb CP290.esdb
    CP297.esdb CP420.esdb CP423.esdb CP424.esdb CP437.esdb CP500.esdb CP50220.esdb CP50221.esdb
    CP50222.esdb CP51932.esdb CP737.esdb CP775.esdb CP850.esdb CP851.esdb CP852.esdb CP853.esdb
    CP855.esdb CP856.esdb CP857.esdb CP858.esdb CP860.esdb CP861.esdb CP862.esdb CP863.esdb
    CP864.esdb CP865.esdb CP866.esdb CP868.esdb CP869.esdb CP870.esdb CP871.esdb CP874.esdb
    CP875.esdb CP880.esdb CP891.esdb CP903.esdb CP904.esdb CP905.esdb CP918.esdb CP922.esdb
    CP932.esdb CP936.esdb CP942.esdb CP942C.esdb CP943.esdb CP943C.esdb CP949.esdb CP950.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/DEC)
_darling_runtime_data(system usr/share/i18n/esdb/DEC
    DECHanyu.esdb DECKanji.esdb DECMCS.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/EBCDIC)
_darling_runtime_data(system usr/share/i18n/esdb/EBCDIC
    EBCDIC-AT-DE-A.esdb EBCDIC-AT-DE.esdb EBCDIC-CA-FR.esdb EBCDIC-DK-NO-A.esdb EBCDIC-DK-NO.esdb
    EBCDIC-ES-A.esdb EBCDIC-ES-S.esdb EBCDIC-ES.esdb EBCDIC-FI-SE-A.esdb EBCDIC-FI-SE.esdb
    EBCDIC-FR.esdb EBCDIC-IT.esdb EBCDIC-PT.esdb EBCDIC-UK.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/EUC)
_darling_runtime_data(system usr/share/i18n/esdb/EUC
    EUC-CN.esdb EUC-JIS-2004.esdb EUC-JP-MS.esdb EUC-JP.esdb EUC-KR.esdb EUC-TW.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/GB)
_darling_runtime_data(system usr/share/i18n/esdb/GB
    GB12345.esdb GB18030.esdb GB2312-80.esdb GBK.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/GEORGIAN)
_darling_runtime_data(system usr/share/i18n/esdb/GEORGIAN
    GEORGIAN-ACADEMY-OldCapital.esdb GEORGIAN-ACADEMY.esdb GEORGIAN-PS-OldCapital.esdb
    GEORGIAN-PS.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/ISO-2022)
_darling_runtime_data(system usr/share/i18n/esdb/ISO-2022
    ISO-2022-CN-EXT.esdb ISO-2022-CN.esdb ISO-2022-JP-1.esdb ISO-2022-JP-2.esdb
    ISO-2022-JP-2004.esdb ISO-2022-JP.esdb ISO-2022-KR.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/ISO-8859)
_darling_runtime_data(system usr/share/i18n/esdb/ISO-8859
    ISO-8859-1.esdb ISO-8859-10.esdb ISO-8859-11.esdb ISO-8859-13.esdb ISO-8859-14.esdb
    ISO-8859-15.esdb ISO-8859-16.esdb ISO-8859-2.esdb ISO-8859-3.esdb ISO-8859-4.esdb
    ISO-8859-5.esdb ISO-8859-6.esdb ISO-8859-7.esdb ISO-8859-8.esdb ISO-8859-9.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/ISO646)
_darling_runtime_data(system usr/share/i18n/esdb/ISO646
    ISO646-BASIC@1983.esdb ISO646-CA.esdb ISO646-CA2.esdb ISO646-CN.esdb ISO646-CU.esdb
    ISO646-DE.esdb ISO646-DK.esdb ISO646-ES.esdb ISO646-ES2.esdb ISO646-FR.esdb ISO646-FR1.esdb
    ISO646-GB.esdb ISO646-HU.esdb ISO646-IRV@1983.esdb ISO646-IT.esdb ISO646-JP-OCR-B.esdb
    ISO646-JP.esdb ISO646-KR.esdb ISO646-NO.esdb ISO646-NO2.esdb ISO646-PT.esdb ISO646-PT2.esdb
    ISO646-SE.esdb ISO646-SE2.esdb ISO646-US.esdb ISO646-YU.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/KAZAKH)
_darling_runtime_data(system usr/share/i18n/esdb/KAZAKH
    KZ1048.esdb PTCP154.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/KOI)
_darling_runtime_data(system usr/share/i18n/esdb/KOI
    KOI7-switched.esdb KOI7.esdb KOI8-C.esdb KOI8-E.esdb KOI8-R.esdb KOI8-RU.esdb KOI8-T.esdb
    KOI8-U.esdb KOI8.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/MISC)
_darling_runtime_data(system usr/share/i18n/esdb/MISC
    ATARIST.esdb C99.esdb CTEXT.esdb HP-ROMAN8.esdb HZ.esdb HZ8.esdb ISO-IR-165.esdb JAVA.esdb
    JISX0201-KANA.esdb JISX0208@1990.esdb JOHAB.esdb MULELAO-1.esdb NEXTSTEP.esdb RISCOS-LATIN1.esdb
    Shift_JIS-2004.esdb Shift_JIS.esdb TDS565.esdb ZW.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/TCVN)
_darling_runtime_data(system usr/share/i18n/esdb/TCVN
    TCVN5712-1.esdb VIQR.esdb VISCII.esdb)

_darling_runtime_dirs(system usr/share/i18n/esdb/UTF)
_darling_runtime_data(system usr/share/i18n/esdb/UTF
    UTF-16-INTERNAL.esdb UTF-16-SWAPPED.esdb UTF-16.esdb UTF-16BE.esdb UTF-16LE.esdb
    UTF-32-INTERNAL.esdb UTF-32-SWAPPED.esdb UTF-32.esdb UTF-32BE.esdb UTF-32LE.esdb UTF-7.esdb
    UTF-8-MAC.esdb UTF-8.esdb)

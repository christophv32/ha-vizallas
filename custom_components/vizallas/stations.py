"""Fixed data of the more important gauges: water, river km, alert levels and records.

Source: Országos Vízügyi Főigazgatóság, data.vizugy.hu (free to use with the source named), December 2026.
Gauges missing from here can still be chosen, only with less detail.
Columns: name; river km; alert level I; II; III; record low; record high (cm)
"""
from __future__ import annotations

from typing import Any

_DATA = """
# Duna
Rajka;1848.3;;;;-325;648
Doborgaz;1839.5;;;;617;1497
Dunaremete;1825.5;530;580;620;-39;722
Nagybajcs;1801;470;540;610;-85;908
Gönyű;1790.6;;;;-93;867
Komárom;1768.4;500;620;680;-39;845
Dunaalmás;1751.8;;;;-48;811
Lábatlan;1737.8;;;;54;829
Esztergom;1718.7;500;600;650;-51;813
Szob;1707.2;;;;-116;733
Nagymaros;1694.6;470;570;650;-102;751
Vác;1679.5;;;;-91;804
Göd;1671;;;;-62;834
Óbuda;1654.5;;;;37;939
Budapest;1646.5;620;700;800;-2;891
Budafok;1636.9;;;;-75;803
Ercsi;1613.2;;;;-135;765
Adony;1598.1;550;650;700;-102;766
Tass;1586.2;750;850;880;56;908
Dunaújváros;1580.6;;;;-120;755
Dunaföldvár;1560.6;;;;-241;721
Paks;1531.3;650;800;900;-140;891
Dombori;1506.8;;;;-155;916
Baja;1478.7;700;800;900;-50;989
Báta, Duna;1464.9;;;;83;789
Duna Dunaszekcső;1460;;;;-32;992
Duna Mohács;1446.9;700;850;950;-36;984
# Szentendrei-Duna
Dunabogdány;26.7;;;;-105;759
Szentendre;10.8;;;;-114;796
# Mosoni-Duna
Mecsér;44.8;;;;15;520
Bácsa;7.7;450;550;600;-41;840
# Tisza
Tivadar;705.7;500;600;700;-350;1014
Vásárosnamény;684.5;600;750;800;-246;943
Lónya;650.8;600;750;800;-319;853
Záhony;627.8;500;600;700;-397;758
Tuzsér;615.7;500;600;700;-109;987
Dombrád;593.1;550;650;750;-206;890
Tiszabercel;569;600;700;800;-147;879
Tokaj;543.1;600;700;800;-184;928
Tiszalök-felső;518.2;;;;-232;831
Tiszalök-alsó;518.1;;;;-372;831
Tiszadob;500.2;;;;-310;783
Tiszapalkonya;484.7;500;600;650;-230;806
Tiszakeszi;464.3;500;600;650;-212;811
Tiszadorogma;446.2;;;;-130;883
Tiszafüred;430.5;650;690;730;-232;881
Tiszaderzs;411.2;;;;556;1055
Kisköre felső;403.5;;;;221;1040
Kisköre alsó;403.1;600;700;800;-342;1030
Tiszaroff;379.3;;;;-283;1088
Tiszabő;369.1;;;;-303;1080
Szolnok;334.6;650;750;800;-301;1041
Martfű;306.9;;;;-347;1003
Tiszaug;267.6;;;;-390;946
Csongrád;246.2;650;750;800;-357;1037
Mindszent;217.8;650;750;850;-293;1062
Algyő;192.7;;;;-245;1056
Szeged;173.6;650;750;850;-250;1009
Tiszasziget;167;;;;50;982
# Balaton
Balaton átlag;;;;;23;155
Siófok;;;;;16;161
Balatonakali;;;;;10;142
Tihany rév;;;;;15;145
# Velencei-tó
Agárd;;;;;3;226
# Fertő tó
Fertőrákos;;;;;-9;105
# Dráva
Dráva Őrtilos;235.9;;;;-185;493
Dráva-Vízvár-Heresznye;187.6;;;;191;867
Dráva Barcs;154.1;;;;-199;618
Dráva Szentborbás;133.1;460;530;560;-127;634
Dráva Drávaszabolcs;77.7;430;480;520;-79;596
# Mura
Letenye;35.6;330;380;430;43;554
Murakeresztúr;10.3;380;440;510;75;585
# Rába
Szentgotthárd;205.9;270;330;370;-116;491
Körmend;158.7;300;380;440;-40;520
Rum;113.7;;;;-60;303
Sárvár;89;250;320;380;-161;490
Ragyogóhíd;73.3;150;250;300;-152;450
Vág;51.4;250;300;350;-125;456
Árpás;29.2;320;420;480;-156;586
Győr;0.4;500;600;650;8;838
# Rábca
Rábcakapi;28.2;250;300;350;24;434
# Marcal
Mórichida;18;250;300;350;-90;391
Gyirmót;1.4;320;400;480;-12;630
# Zala
Zalalövő;100.2;;;;24;433
Zalaegerszeg;78.3;;;;25;417
Zalabér;54.7;;;;-124;296
Zalaapáti;22.8;250;280;330;49;424
# Ipoly
Ipolytarnóc;147.3;;;;19;432
Nógrádszakál;136.7;330;350;370;15;393
Balassagyarmat;93.7;300;350;400;-126;474
Ipolytölgyes;17.2;420;470;520;60;611
# Sajó
Sajópüspöki;123.5;200;250;300;2;416
Bánréve;120.7;;;;-29;499
Sajószentpéter;76.5;250;300;350;26;406
Felsőzsolca;49.4;300;350;400;-16;512
Ónod;30.8;;;;10;520
# Hernád
Hidasnémeti;97;200;250;300;-139;503
Gibárt;65.5;300;350;400;-15;555
Gesztely;24.4;250;300;350;-32;517
# Bodrog
Felsőberecki;47.7;550;650;700;12;795
Sárospatak;37.3;500;600;650;-2;740
# Szamos
Csenger;49.4;500;650;700;-170;902
Tunyogmatolcs;20;600;750;850;-113;1040
# Kraszna
Ágerdőmajor;44.9;470;550;580;-26;651
Kocsord;22.6;450;530;580;-72;702
# Túr
Garbolc;27.7;300;400;450;-145;646
Sonkád;11.5;300;400;450;-7;629
# Maros
Nagylak;49.3;;;;-42;393
Apátfalva;32.2;;;;-131;524
Makó;24.5;400;450;500;-127;625
# Berettyó
Pocsaj;68.2;400;450;500;-77;542
Berettyóújfalu;43.4;300;400;450;-166;512
Szeghalom;6.5;300;400;500;-59;678
# Sebes-Körös
Körösszakál;54.4;250;350;400;-212;518
Körösladány;9.5;400;500;600;-68;815
# Fekete-Körös
Ant;20.3;500;600;700;-98;1000
Remete;4.4;500;600;700;-84;916
# Fehér-Körös
Gyula;4.7;350;450;550;-210;786
# Kettős-Körös
Békés;23.4;550;650;750;-140;972
Köröstarcsa;7.1;;;;-111;909
# Hármas-Körös
Gyoma;79.2;550;650;750;-116;918
Szarvas;53.7;600;700;800;-148;986
Kunszentmárton;21.2;;;;-244;1041
# Zagyva
Apc;119.2;250;300;350;15;387
Hatvan alsó;104;310;350;400;9;473
Szentlőrinckáta;87.8;220;270;320;-3;359
Jászberény;67.7;;;;-3;467
Jásztelek;54.8;350;450;500;71;650
# Tarna
Sirok;61.9;;;;33;314
Verpelét;51.4;;;;11;568
Tarnaméra;24.3;250;300;350;16;500
Tarnaörs;11.9;250;300;350;64;564
# Sió
Simontornya;74.3;500;550;600;14;682
Szekszárd (Palánk);18.8;500;600;650;2;680
# Kapos
Dombóvár;60.4;230;290;350;-46;496
Kurd;43.7;260;330;390;38;482
Pincehely;7.9;230;270;320;-12;560
"""


def _number(value: str) -> float | None:
    return float(value) if value else None


def _load() -> dict[tuple[str, int], dict[str, Any]]:
    out: dict[tuple[str, int], dict[str, Any]] = {}
    water = ""
    for line in _DATA.strip().splitlines():
        if line.startswith("# "):
            water = line[2:]
            continue
        name, *numbers = line.split(";")
        km, k1, k2, k3, low, high = (_number(n) for n in numbers)
        out[(name, int(high))] = {"viz": water, "fkm": km, "fokok": [k1, k2, k3], "lkv": low}
    return out


# by name and record high, because a few names occur twice in the feed
STATIONS = _load()

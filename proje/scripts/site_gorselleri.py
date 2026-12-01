# -*- coding: utf-8 -*-
"""Tanitim sayfasindaki uc yontem figuru, Turkce ve Ingilizce (2026-12-01).

Cizimler ara rapor betikleriyle ayni (rapor/ara_rapor_gorseller_2026-11-08/gorseller.py Ek 2/Ek 3,
scripts/ara_rapor_pdf.py IoU grafigi); burada yalniz dil secenegi eklendi.
Cikti: uygulama/web/static/gorseller/{geometri,mevcut_ges,iou}.png ve *_en.png
  python proje/scripts/site_gorselleri.py [catilar.gpkg] [test_referans klasoru] [cikti klasoru]
"""
import os
import sys
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker
from matplotlib.patches import Patch

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo koku
GP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser('~'), 'Desktop', 'Projeler', 'CatiGunes', 'CatiGunes_Model_Verisi', 'catilar.gpkg')
TR_KLASOR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(KOK, 'proje', 'veri', 'elle', 'test_referans')
CIKTI = sys.argv[3] if len(sys.argv) > 3 else os.path.join(KOK, 'uygulama', 'web', 'static', 'gorseller')
METIN, IKINCIL, ZEMIN = '#1f1f1d', '#5f5e5a', '#d9d8d2'
MAVI, TURUNCU, YESIL = '#2a78d6', '#e8710a', '#1baf7a'
UTM = 32635
# site yazi tipi Inter; kurulu degilse matplotlib DejaVu Sans'a duser
plt.rcParams['font.family'] = ['Inter', 'DejaVu Sans']

S = {  # Turkce, Ingilizce
    'geo_baslik': ('Son geometri kaynağı', 'Final geometry source'),
    'sam': ('SAM', 'SAM'), 'insan': ('İnsan çizimi', 'Human drawing'), 'ayak_izi': ('Ayak izi', 'Footprint'),
    'ges_baslik': ('Mevcut GES durumu', 'Existing PV status'),
    'panel_yok': ('Panelsiz', 'No panels'), 'tam_dolu': ('Tamamen panelli', 'Fully panelled'),
    'kismi_panel_dusuldu': ('Kısmen panelli', 'Partly panelled'),
    'g_tumu': ('Test seti (tümü)', 'Test set (all)'), 'g_sup0': ('Şüpheli işaretsiz', 'Not flagged'),
    'g_sup1': ('Şüpheli işaretli', 'Flagged as uncertain'), 'g_sanayi': ('Sanayi', 'Industrial'), 'g_okul': ('Okul', 'School'),
    'hedef': ('hedef', 'target'), 'ii': ('insan↔insan', 'human↔human'),
    'x_iou': ('SAM ↔ insan çizimi, medyan IoU', 'SAM ↔ human drawing, median IoU'),
}


def yazi(k, en):
    return S[k][1 if en else 0]


def sayi(x, en, b=2):
    s = f'{x:.{b}f}'
    return s if en else s.replace('.', ',')


def harita(ax, sinir):
    sinir.boundary.plot(ax=ax, color=IKINCIL, lw=.7, zorder=1)
    ax.set_axis_off(); ax.set_aspect('equal')
    x0, y0, x1, y1 = sinir.total_bounds
    ax.plot([x1 - 650, x1 - 150], [y0 + 70, y0 + 70], color=METIN, lw=2, solid_capstyle='butt', zorder=6)
    ax.text(x1 - 400, y0 + 100, '500 m', ha='center', va='bottom', fontsize=7.5, color=METIN)


def haritalar(en):
    c = gpd.read_file(GP, layer='catilar', engine='pyogrio')
    s = gpd.read_file(GP, layer='cati_son', engine='pyogrio')[['cati_id', 'geometry']]
    c = s.merge(c.drop(columns='geometry'), on='cati_id').to_crs(UTM)
    bn = gpd.read_file(GP, layer='sinirlar', engine='pyogrio').to_crs(UTM)
    osb = c[c.bolge == 'ataturk_osb']
    sin = bn[bn.etiket.astype(str).str.contains('osb', case=False)]
    ek = '_en' if en else ''
    # geometri kaynagi
    fig, ax = plt.subplots(figsize=(6.6, 5.2), dpi=200); harita(ax, sin)
    h = []
    for k, r in (('sam', MAVI), ('insan', TURUNCU), ('ayak_izi', YESIL)):
        d = osb[osb.geometri_kaynagi == k]
        d.plot(ax=ax, color=r, edgecolor='white', linewidth=.15, zorder=3)
        h.append(Patch(color=r, label='%s (%d)' % (yazi(k, en), len(d))))
    fig.legend(handles=h, loc='upper left', bbox_to_anchor=(.02, .97), frameon=False, fontsize=8,
               title=yazi('geo_baslik', en), title_fontsize=8, alignment='left')
    fig.tight_layout(pad=.2); fig.savefig(os.path.join(CIKTI, f'geometri{ek}.png'), facecolor='white'); plt.close(fig)
    # mevcut GES
    fig, ax = plt.subplots(figsize=(6.6, 5.2), dpi=200); harita(ax, sin)
    osb[osb.panel_durumu == 'panel_yok'].plot(ax=ax, color=ZEMIN, edgecolor='white', linewidth=.15, zorder=2)
    h = [Patch(color=ZEMIN, label='%s (%d)' % (yazi('panel_yok', en), (osb.panel_durumu == 'panel_yok').sum()))]
    for k, r in (('tam_dolu', MAVI), ('kismi_panel_dusuldu', TURUNCU)):
        d = osb[osb.panel_durumu == k]
        d.plot(ax=ax, color=r, edgecolor='white', linewidth=.15, zorder=3)
        h.append(Patch(color=r, label='%s (%d)' % (yazi(k, en), len(d))))
    fig.legend(handles=h, loc='upper left', bbox_to_anchor=(.02, .97), frameon=False, fontsize=8,
               title=yazi('ges_baslik', en), title_fontsize=8, alignment='left')
    fig.tight_layout(pad=.2); fig.savefig(os.path.join(CIKTI, f'mevcut_ges{ek}.png'), facecolor='white'); plt.close(fig)


def iou(en):
    t = pd.read_csv(os.path.join(TR_KLASOR, 'iou_sonuc.csv'))
    ii = pd.read_csv(os.path.join(TR_KLASOR, 'iou_insan_insan.csv')).iou_insan_insan.median()
    te = t[t.set == '1_test_referans']
    gruplar = [('g_tumu', te), ('g_sup0', te[~te.supheli]), ('g_sup1', te[te.supheli]),
               ('g_sanayi', te[te.tur == 'sanayi']), ('g_okul', te[te.tur == 'okul'])]
    fig, ax = plt.subplots(figsize=(7.2, 2.6), dpi=200)
    ad = [yazi(g[0], en) for g in gruplar][::-1]
    val = [g[1].iou_sam_insan.median() for g in gruplar][::-1]
    n = [len(g[1]) for g in gruplar][::-1]
    ax.barh(ad, val, color=MAVI, height=0.55)
    for y, (v, k) in enumerate(zip(val, n)):
        ax.text(v + 0.01, y, sayi(v, en) + f'  (n={k})', va='center', fontsize=8, color='#52514e')
    ax.axvline(0.70, color='#52514e', lw=1, ls='--')
    ax.text(0.70, len(ad) - 0.35, yazi('hedef', en) + ' ' + sayi(.7, en), fontsize=7.5, color='#52514e', ha='center')
    ax.axvline(ii, color='#52514e', lw=1, ls=':')
    ax.text(ii, len(ad) - 0.35, yazi('ii', en) + ' ' + sayi(ii, en), fontsize=7.5, color='#52514e', ha='center')
    ax.set_xlim(0, 1.1)
    ax.set_xlabel(yazi('x_iou', en), fontsize=8, color='#52514e')
    ax.tick_params(labelsize=8, colors='#52514e')
    if not en:  # Turkce eksende ondalik virgul
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: sayi(x, False, 1)))
    for s_ in ('top', 'right'):
        ax.spines[s_].set_visible(False)
    ax.grid(axis='x', color='#e6e6e3', lw=0.6); ax.set_axisbelow(True)
    plt.tight_layout()
    plt.savefig(os.path.join(CIKTI, 'iou_en.png' if en else 'iou.png'), facecolor='white'); plt.close(fig)


if __name__ == '__main__':
    os.makedirs(CIKTI, exist_ok=True)
    for en in (False, True):
        haritalar(en); iou(en)
    print('tamam:', CIKTI)

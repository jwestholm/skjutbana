"""PANG! damage ledger: the score is the cost of what you broke, in kronor.

Game rules only (engine objects/physics stay untouched). Prices are rough Swedish
retail estimates for fun, not quotes. A hit that does not destroy a part is a
repair (wood, fabric, metal, plastic); a destroyed part is replaced. Glass,
ceramics, screens and bulbs cannot be repaired. Parts destroyed by the same shot
or by falling/collapsing afterwards are charged as follow-up/chain damage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re

# Whole-item price in SEK.
PRICE_SEK = {
    'alarm_clock': 249, 'analog_clock': 299, 'aquarium': 2500, 'bathroom_bin': 199, 'bathroom_scale': 349,
    'bedside_carafe': 199, 'bedside_drawer': 1295, 'bedside_lamp': 499, 'bedside_tray': 149, 'blender': 899,
    'book_stack': 450, 'candle': 79, 'cd_rack': 299, 'ceramic_figurine': 349, 'ceramic_pitcher': 299,
    'chopping_board': 199, 'clothes_basket': 249, 'coat_stand': 699, 'coffee_maker': 1199, 'computer_mouse': 399,
    'decor_lantern': 349, 'desk_fan': 499, 'desk_lamp': 599, 'desk_organizer': 149, 'desk_speaker': 1499,
    'desktop_pc': 14995, 'detergent_bottle': 89, 'dresser': 2995, 'drinking_glass': 49, 'egg_carton': 45,
    'electric_razor': 899, 'electric_toothbrush': 699, 'floor_speaker': 4995, 'flower_pot': 249, 'fridge': 9995,
    'fruit_bowl': 249, 'frying_pan': 399, 'game_console': 5995, 'glass_bowl': 199, 'glass_carafe': 249,
    'glass_storage_jar': 129, 'globe': 499, 'hair_dryer': 499, 'headphones': 1995, 'jewelry_box': 399,
    'kettle': 499, 'key_cabinet': 349, 'keyboard': 899, 'kitchen_scale': 249, 'knife_block': 1299,
    'laptop': 11995, 'laundry_basket': 199, 'mail_holder': 149, 'medicine_cabinet': 1495, 'microphone': 1299,
    'microwave': 1495, 'mirror': 799, 'monitor': 2995, 'painting': 2500, 'pasta_jar': 129, 'perfume_bottle': 895,
    'picture_frame': 199, 'plate': 79, 'printer': 1995, 'radiator': 3500, 'record_player': 2995, 'remote': 199,
    'rice_cooker': 799, 'router': 1295, 'saucepan': 499, 'shampoo_bottle': 69, 'shoe_rack': 899,
    'small_bookshelf': 799, 'soap_dispenser': 149, 'spice_rack': 299, 'spray_bottle': 59, 'stand_mixer': 4995,
    'standing_mirror': 1495, 'storage_tote': 199, 'suitcase': 1495, 'table_lamp': 699, 'tablet': 5995,
    'tissue_box': 39, 'toaster': 599, 'toilet_brush': 149, 'toilet_roll_holder': 199, 'tool_caddy': 299,
    'toothbrush_cup': 99, 'towel_rack': 499, 'tv': 8995, 'umbrella_stand': 349, 'vacuum': 2995, 'vase': 399,
    'vintage_radio': 1995, 'wall_clock': 449, 'wardrobe': 4995, 'washing_machine': 6995, 'watering_can': 149,
    'window': 6500, 'wine_bottle': 189, 'basin_tap': 3995, 'ceiling_linear': 1495, 'ceiling_linen': 1995,
    'ceiling_metal': 1295, 'ceiling_opal': 899, 'extractor_hood': 4995, 'toilet': 4995,
    # Originals by Karolinermålaren Malmgren, owned by Jimmy and Oscar (konst.se prices 2026-12-02).
    'karoliner_bred_kavallerichock': 5500, 'karoliner_dricker_ol': 3000, 'karoliner_kronan': 5500, 'karoliner_ara': 3000,
}
NAME_SV = {
    'alarm_clock': 'Väckarklocka', 'analog_clock': 'Bordsklocka', 'aquarium': 'Akvarium', 'bathroom_bin': 'Papperskorg',
    'bathroom_scale': 'Badrumsvåg', 'bedside_carafe': 'Vattenkaraff', 'bedside_drawer': 'Nattduksbord', 'bedside_lamp': 'Sänglampa',
    'bedside_tray': 'Bricka', 'blender': 'Mixer', 'book_stack': 'Böcker', 'candle': 'Ljus', 'cd_rack': 'CD-ställ',
    'ceramic_figurine': 'Porslinsfigur', 'ceramic_pitcher': 'Kanna', 'chopping_board': 'Skärbräda', 'clothes_basket': 'Klädkorg',
    'coat_stand': 'Klädhängare', 'coffee_maker': 'Kaffebryggare', 'computer_mouse': 'Datormus', 'decor_lantern': 'Lykta',
    'desk_fan': 'Bordsfläkt', 'desk_lamp': 'Skrivbordslampa', 'desk_organizer': 'Pennställ', 'desk_speaker': 'Högtalare',
    'desktop_pc': 'Speldator', 'detergent_bottle': 'Tvättmedel', 'dresser': 'Byrå', 'drinking_glass': 'Glas',
    'egg_carton': 'Äggkartong', 'electric_razor': 'Rakapparat', 'electric_toothbrush': 'Eltandborste', 'floor_speaker': 'Golvhögtalare',
    'flower_pot': 'Krukväxt', 'fridge': 'Kylskåp', 'fruit_bowl': 'Fruktskål', 'frying_pan': 'Stekpanna', 'game_console': 'Spelkonsol',
    'glass_bowl': 'Glasskål', 'glass_carafe': 'Karaff', 'glass_storage_jar': 'Glasburk', 'globe': 'Jordglob', 'hair_dryer': 'Hårfön',
    'headphones': 'Hörlurar', 'jewelry_box': 'Smyckeskrin', 'kettle': 'Vattenkokare', 'key_cabinet': 'Nyckelskåp', 'keyboard': 'Tangentbord',
    'kitchen_scale': 'Köksvåg', 'knife_block': 'Knivblock', 'laptop': 'Bärbar dator', 'laundry_basket': 'Tvättkorg', 'mail_holder': 'Brevställ',
    'medicine_cabinet': 'Badrumsskåp', 'microphone': 'Mikrofon', 'microwave': 'Mikrovågsugn', 'mirror': 'Spegel', 'monitor': 'Bildskärm',
    'painting': 'Tavla', 'pasta_jar': 'Pastaburk', 'perfume_bottle': 'Parfym', 'picture_frame': 'Fotoram', 'plate': 'Tallrik',
    'printer': 'Skrivare', 'radiator': 'Element', 'record_player': 'Skivspelare', 'remote': 'Fjärrkontroll', 'rice_cooker': 'Riskokare',
    'router': 'Router', 'saucepan': 'Kastrull', 'shampoo_bottle': 'Schampo', 'shoe_rack': 'Skoskåp', 'small_bookshelf': 'Bokhylla',
    'soap_dispenser': 'Tvålpump', 'spice_rack': 'Kryddhylla', 'spray_bottle': 'Sprayflaska', 'stand_mixer': 'Köksmaskin',
    'standing_mirror': 'Golvspegel', 'storage_tote': 'Förvaringslåda', 'suitcase': 'Resväska', 'table_lamp': 'Bordslampa',
    'tablet': 'Surfplatta', 'tissue_box': 'Näsdukar', 'toaster': 'Brödrost', 'toilet_brush': 'Toalettborste',
    'toilet_roll_holder': 'Pappershållare', 'tool_caddy': 'Städhink', 'toothbrush_cup': 'Tandborstmugg', 'towel_rack': 'Handdukshängare',
    'tv': 'TV', 'umbrella_stand': 'Paraplyställ', 'vacuum': 'Dammsugare', 'vase': 'Vas', 'vintage_radio': 'Radio', 'wall_clock': 'Väggklocka',
    'wardrobe': 'Garderob', 'washing_machine': 'Tvättmaskin', 'watering_can': 'Vattenkanna', 'window': 'Fönster', 'wine_bottle': 'Vinflaska',
    'basin_tap': 'Handfat', 'ceiling_linear': 'Taklampa', 'ceiling_linen': 'Taklampa', 'ceiling_metal': 'Taklampa', 'ceiling_opal': 'Plafond',
    'extractor_hood': 'Köksfläkt', 'toilet': 'Toalett',
    'karoliner_bred_kavallerichock': 'Bred kavallerichock (original)', 'karoliner_dricker_ol': 'Karoliner dricker öl (original)',
    'karoliner_kronan': 'Kronan (original)', 'karoliner_ara': 'Ära (original)',
}
# Furniture pack kinds are matched by keyword (first match wins): (keyword, price, Swedish name).
FURNITURE = (
    ('seat_cushion', 995, 'Sittdyna'), ('back_cushion', 795, 'Ryggdyna'), ('chaise_cushion', 1295, 'Divandyna'),
    ('throw_pillow', 299, 'Prydnadskudde'), ('pillow', 249, 'Kudde'), ('sofa', 12995, 'Soffa'), ('rug', 1995, 'Matta'),
    ('coffee_table', 2495, 'Soffbord'), ('display_cabinet', 3995, 'Vitrinskåp'), ('kitchen_rear_cabinet', 24995, 'Köksinredning'),
    ('rear_cabinet', 3995, 'Skåp'), ('kitchen_table', 2995, 'Köksbord'), ('study_chair', 1995, 'Kontorsstol'), ('chair', 995, 'Stol'),
    ('wall_shelf', 399, 'Vägghylla'), ('window_sill', 1200, 'Fönsterbänk'), ('basin_cabinet', 2995, 'Kommod'), ('bed', 7995, 'Säng'),
    ('detail_cube', 299, 'Pall'), ('curtain_rail', 299, 'Gardinstång'), ('curtain', 499, 'Gardin'), ('hall_door', 5995, 'Dörr'),
    ('peg_rail', 299, 'Knopplist'), ('bookcase', 2495, 'Bokhylla'), ('study_table', 3995, 'Skrivbord'), ('side_table', 999, 'Sidobord'),
    ('tv_bench', 1995, 'TV-bänk'),
)
PART_SV = {
    'screen': 'skärm', 'glass': 'glas', 'bulb': 'glödlampa', 'shade': 'skärm', 'mount': 'armatur', 'frame': 'stomme', 'case': 'hölje',
    'stand': 'fot', 'body': '', 'lid': 'lock', 'door': 'dörr', 'top': 'skiva', 'leg': 'ben', 'shelf': 'hyllplan', 'seat': 'sits',
    'back': 'rygg', 'drawer': 'låda', 'fabric': '', 'cushion': '', 'mattress': 'madrass', 'fish': 'fiskar', 'water': 'vatten',
    'base': 'fot', 'panel': 'panel', 'mirror': 'spegelglas', 'face': 'urtavla', 'art': 'motiv', 'tap': 'kran', 'basin': 'tvättställ',
    'canvas': 'duk', 'pencils': 'pennor', 'peg': 'knopp', 'cup': 'kopp', 'jug': 'kanna', 'pump': 'pump', 'cap': 'kork', 'leaves': 'blad', 'tissue': 'papper',
    'box': '', 'carton': 'kartong', 'egg': 'ägg', 'disc': 'skiva', 'knife': 'kniv', 'block': 'block', 'jar': 'burk', 'book': 'bok',
    'bottom': 'nedersta', 'middle': 'mittersta', 'blades': 'blad', 'guard': 'galler', 'cone': 'element', 'cones': 'element',
    'fans': 'fläktar', 'side_glass': 'sidoglas', 'keys': 'nycklar', 'latch': 'spanjolett', 'globe': 'glob', 'mic': 'mikrofon',
    'record': 'skiva', 'arm': 'tonarm', 'grille': 'galler', 'tuner': 'ratt', 'towel_left': 'handduk', 'towel_right': 'handduk',
    'rail': 'stång', 'roll': 'rulle', 'bracket': 'hållare', 'brush': 'borste', 'holder': 'hållare', 'umbrellas': 'paraplyer',
    'pot': 'kruka', 'nozzle': 'munstycke', 'beater': 'visp', 'plate': 'våg', 'toast': 'bröd', 'trigger': 'spray', 'letters': 'brev',
    'rack': 'ställ', 'bottles': 'flaskor', 'basket': 'korg', 'coat': 'rock', 'candle': 'ljus', 'disc0': 'skiva', 'filter': 'filter',
    'cistern': 'cistern', 'bowl': 'skål', 'valve': 'ventil', 'antennas': 'antenner', 'band': 'bygel', 'cups': 'kåpor',
    'upper_door': 'övre dörr', 'lower_door': 'nedre dörr', 'door_left': 'vänster dörr', 'door_right': 'höger dörr', 'head': 'skärhuvud',
}
FIXED_PART_SEK = {'bulb': 25}
NO_REPAIR = ('glass', 'ceramic', 'paper')
NO_REPAIR_PARTS = ('screen', 'bulb', 'mirror', 'glass', 'fish', 'water')
# Consequential damage when a part is destroyed: (kind, part) -> (description, SEK).
CONSEQUENCES = {('aquarium', 'glass'): ('Vattenskada golv', 6500), ('washing_machine', 'door'): ('Vattenskada golv', 6500),
                ('basin_tap', 'tap'): ('Vattenskada badrum', 4500), ('toilet', 'cistern'): ('Vattenskada badrum', 4500),
                ('fridge', 'case'): ('Förstörd mat', 800)}
REPAIR_SHARE = .15
FALL_SHARE = .35       # something that falls to the floor is damaged, not necessarily destroyed
# Room surfaces ("ALLT ska gå att skjuta sönder"): (label, SEK per bullet hole) per room template.
_WALL = {'living': ('Tapet', 150), 'bedroom': ('Tapet', 150), 'hall': ('Tapet', 150), 'study': ('Panelvägg', 250),
         'kitchen': ('Målad vägg', 150), 'bathroom': ('Kakelvägg', 350), 'utility': ('Målad vägg', 150)}
_FLOOR = {'kitchen': ('Klinkergolv', 400), 'bathroom': ('Klinkergolv', 400), 'utility': ('Klinkergolv', 400)}


def surface_price(template, surface):
    if surface == 'wall':
        return _WALL.get(template, ('Vägg', 150))
    if surface == 'floor':
        return _FLOOR.get(template, ('Parkettgolv', 450))
    return ('Innertak', 200)


def _kind_key(kind):
    return kind[5:] if kind.startswith('home_') else kind


def item_price_and_name(kind):
    key = _kind_key(kind)
    if key in PRICE_SEK:
        return PRICE_SEK[key], NAME_SV.get(key, key.replace('_', ' ').capitalize())
    for word, price, name in FURNITURE:
        if word in key:
            return price, name
    return 300, key.replace('furn_', '').replace('_', ' ').capitalize()


def _part_root(part):
    return re.sub(r'(_region)?_?\d+$', '', part)


def part_weight(part):
    root = _part_root(part)
    if root in ('leg', 'peg', 'latch', 'knife', 'jar', 'disc', 'egg', 'book', 'antennas', 'valve', 'cap', 'pump', 'trigger'):
        return .35
    if root in ('frame', 'case', 'body', 'top', 'base', 'basin', 'bowl', 'mattress', 'fabric', 'cushion'):
        return 3.
    if root in ('screen',):
        return 6.
    if root in ('canvas',):
        return 12.
    return 1.


def part_values(kind, parts):
    """SEK per part: fixed-price parts first, the rest split by part weight."""
    price, _ = item_price_and_name(kind)
    fixed = {p: FIXED_PART_SEK[_part_root(p)] for p in parts if _part_root(p) in FIXED_PART_SEK}
    rest = [p for p in parts if p not in fixed]
    remaining = max(0, price - sum(fixed.values()))
    total_w = sum(part_weight(p) for p in rest) or 1.
    values = dict(fixed)
    for p in rest:
        values[p] = remaining * part_weight(p) / total_w
    return values


PART_SV_BY_KIND = {('book_stack', 'top'): 'översta'}     # 'top' is a table top elsewhere


def part_label(kind, part):
    _, name = item_price_and_name(kind)
    root = _part_root(part)
    sub = next((v for (k, r), v in PART_SV_BY_KIND.items() if r == root and k in (kind or '')), None)
    if sub is None:
        sub = PART_SV.get(root, root.replace('_', ' '))
    return f'{name} – {sub}' if sub else name


def round_sek(value):
    return int(value) if value < 100 else int(round(value / 10.) * 10)


def fmt_sek(value):
    return f'{int(round(value)):,}'.replace(',', ' ') + ' kr'


@dataclass
class Line:
    item: str
    action: str      # Reparation | Ersättning | Följdskada | Kedjereaktion
    sek: int
    shot: int
    xy: tuple | None = None   # screen point for the price pop-up
    object_id: str | None = None


@dataclass
class DamageLedger:
    lines: list = field(default_factory=list)
    charged: dict = field(default_factory=dict)      # object_id -> SEK already charged
    replaced: set = field(default_factory=set)       # object ids paid as destroyed
    consequences: set = field(default_factory=set)

    @property
    def total(self):
        return sum(line.sek for line in self.lines)

    def _value(self, obj, spec):
        kind = obj.metadata.get('prop_kind') or obj.metadata.get('sprite_kind')
        return part_values(kind, list(spec['parts']))[obj.part_id], kind

    def _add(self, item, action, sek, shot):
        sek = round_sek(sek)
        if sek <= 0:
            return None
        line = Line(item, action, sek, shot)
        self.lines.append(line)
        return line

    def charge_hit(self, obj, spec, shot):
        """The shot's own part: repair if it survived and can be repaired, else replace."""
        value, kind = self._value(obj, spec)
        material = spec['parts'][obj.part_id].get('material')
        label = part_label(kind, obj.part_id)
        if obj.damage_model.depleted:
            return self._replace(obj, spec, shot, 'Ersättning')
        if material in NO_REPAIR or _part_root(obj.part_id) in NO_REPAIR_PARTS:
            # A cracked screen/mirror/glass is replaced even if it still hangs together.
            return self._replace(obj, spec, shot, 'Ersättning')
        already = self.charged.get(obj.object_id, 0)
        sek = min(max(40., value * REPAIR_SHARE), max(0., value - already))
        line = self._add(label, 'Reparation', sek, shot)
        if line:
            line.xy = getattr(getattr(obj, 'geometry', None), 'center', None)
            self.charged[obj.object_id] = already + line.sek
        return [line] if line else []

    def _replace(self, obj, spec, shot, action):
        if obj.object_id in self.replaced:
            return []
        value, kind = self._value(obj, spec)
        self.replaced.add(obj.object_id)
        out = []
        line = self._add(part_label(kind, obj.part_id), action, value - self.charged.get(obj.object_id, 0), shot)
        center = getattr(getattr(obj, 'geometry', None), 'center', None)
        if line:
            line.xy = center; line.object_id = obj.object_id
            self.charged[obj.object_id] = self.charged.get(obj.object_id, 0) + line.sek
            out.append(line)
        key = (_kind_key(kind), _part_root(obj.part_id))
        if key in CONSEQUENCES and (obj.entity_id, key) not in self.consequences:
            self.consequences.add((obj.entity_id, key))
            text, sek = CONSEQUENCES[key]
            extra = self._add(text, 'Följdskada', sek, shot)
            if extra:
                extra.xy = center
                out.append(extra)
        return out

    def charge_surface(self, template, surface, shot, xy):
        label, sek = surface_price(template, surface)
        line = self._add(label + ' – hål', 'Reparation', sek, shot)
        if line:
            line.xy = xy
        return [line] if line else []

    def charge_fall(self, objects, spec, shot):
        """A thing that fell (its support broke) is damaged: FALL_SHARE of its unbroken parts, one line.
        If it later breaks on landing, the replacement only charges the rest (charged per object)."""
        if not objects:
            return []
        kind = objects[0].metadata.get('prop_kind') or objects[0].metadata.get('sprite_kind')
        values = part_values(kind, list(spec['parts']))
        total = 0.
        for obj in objects:
            if obj.object_id in self.replaced or obj.part_id not in values:
                continue
            share = min(values[obj.part_id] * FALL_SHARE, values[obj.part_id] - self.charged.get(obj.object_id, 0))
            if share > 0:
                self.charged[obj.object_id] = self.charged.get(obj.object_id, 0) + share
                total += share
        line = self._add(item_price_and_name(kind)[1] + ' – nedfallen', 'Kedjereaktion', total, shot)
        if line:
            line.xy = getattr(getattr(objects[0], 'geometry', None), 'center', None); line.object_id = objects[0].object_id
        return [line] if line else []

    def sync(self, objects, specs, shot, action):
        """Charge every destroyed part not yet paid: same-shot follow-ups or chain reactions."""
        out = []
        for obj in objects:
            if obj.damage_model is None or not obj.damage_model.depleted or obj.object_id in self.replaced:
                continue
            kind = obj.metadata.get('prop_kind') or obj.metadata.get('sprite_kind')
            spec = specs.get(kind)
            if spec is None or obj.part_id not in spec.get('parts', {}):
                continue
            out.extend(self._replace(obj, spec, shot, action))
        return out


def invoice_rows(ledger, limit=14):
    """Group identical item/action rows for the invoice (most expensive first)."""
    grouped = {}
    for line in ledger.lines:
        key = (line.item, line.action)
        count, sek = grouped.get(key, (0, 0))
        grouped[key] = (count + 1, sek + line.sek)
    rows = sorted(((item, action, count, sek) for (item, action), (count, sek) in grouped.items()), key=lambda r: -r[3])
    if len(rows) > limit:
        rest = rows[limit - 1:]
        rows = rows[:limit - 1] + [(f'Övrigt ({len(rest)} rader)', '', sum(r[2] for r in rest), sum(r[3] for r in rest))]
    return rows

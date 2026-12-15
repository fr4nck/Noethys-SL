# -*- coding: utf-8 -*-
"""Audit 14/12/2026 - chargement LECTURE SEULE d'un dump mysqldump (.nod) vers une
copie SQLite isolee. N'ecrit jamais dans l'archive source ni sur un serveur.

Usage : python -I charger_dump_sqlite.py <archive.nod> <membre.sql> <sortie.sqlite>
La sortie doit etre hors depot Git (donnees personnelles).
"""
import os, re, sqlite3, sys, zipfile, collections

def convertir_valeurs(s):
    """Convertit les litteraux chaine MySQL (\' \\ \n ...) en litteraux SQLite."""
    out = []; i = 0; n = len(s)
    esc = {'n': '\n', 'r': '\r', 't': '\t', '0': '\x00', 'Z': '\x1a', 'b': '\b'}
    while i < n:
        c = s[i]
        if c == "'":
            i += 1; buf = []
            while True:
                c = s[i]
                if c == chr(92):
                    d = s[i + 1]; buf.append(esc.get(d, d)); i += 2
                elif c == "'":
                    if i + 1 < n and s[i + 1] == "'":
                        buf.append("'"); i += 2
                    else:
                        i += 1; break
                else:
                    buf.append(c); i += 1
            out.append("'" + "".join(buf).replace("\x00", "").replace("'", "''") + "'")
        elif c == "0" and s[i + 1:i + 2] == "x" and (not out or out[-1] in ",("):
            j = i + 2
            while j < n and s[j] in "0123456789ABCDEFabcdef":
                j += 1
            out.append("X'" + s[i + 2:j] + "'"); i = j
        else:
            out.append(c); i += 1
    return "".join(out)

def compter_tuples(valeurs_sqlite):
    # nombre de tuples = nombre de "),(" hors chaines + 1 ; calcule apres chargement via SQL
    return None

def main(archive, membre, sortie):
    if os.path.exists(sortie):
        raise SystemExit("Sortie deja presente : %s (supprimer manuellement)" % sortie)
    cn = sqlite3.connect(sortie)
    cn.execute("PRAGMA journal_mode=OFF"); cn.execute("PRAGMA synchronous=OFF")
    attendu = collections.Counter()
    create = None; table = None
    with zipfile.ZipFile(archive) as z, z.open(membre) as f:
        for raw in f:
            l = raw.decode("utf-8")
            if create is not None:
                if l.startswith(")"):
                    cols = [c for c in create if c]
                    cn.execute('CREATE TABLE "%s" (%s)' % (table, ", ".join(cols)))
                    create = None
                else:
                    m = re.match(r"\s*`(\w+)`\s+([a-z]+)", l)
                    if m:
                        create.append('"%s" %s' % (m.group(1), m.group(2).upper()))
                continue
            m = re.match(r"CREATE TABLE `(\w+)`", l)
            if m:
                table = m.group(1); create = []; continue
            m = re.match(r"INSERT INTO `(\w+)` VALUES (.*);\s*$", l, re.S)
            if m:
                t, vals = m.group(1), convertir_valeurs(m.group(2))
                avant = cn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
                cn.execute('INSERT INTO "%s" VALUES %s' % (t, vals))
                apres = cn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
                attendu[t] += apres - avant
    cn.commit()
    tables = [r[0] for r in cn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("tables=%d lignes=%d" % (len(tables), sum(attendu.values())))
    cn.close()

if __name__ == "__main__":
    main(*sys.argv[1:4])

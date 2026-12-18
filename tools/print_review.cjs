// Write a file:// review. The vote key follows artwork and geometry, independent of the order or camera.
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const out = path.resolve(__dirname, '../captures/atelier-objets')
const groups = {
    'Animaux': [
        ['seagull','Mouette','Plumes gris perle, pointes ardoise et œil cerclé d’or. Une impression commune aux trois niveaux de détail PC.'],
    ],
    'À bord': [
        ['hipflask','Flasque de navigateur','Cuir fauve, couture sellier et rose des vents sur émail vert.'],
        ['telescope','Longue-vue','Tube gradué, bagues en laiton et manchon de cuir.'],
        ['rowingboat_1','Canot','Coque en bois, liseré vert et clous le long du plat-bord.'],
        ['rowingboat_0','Aviron','Pale en bois rayée de vert, repère à la rose des vents et manchon de cuir.'],
        ['daveypipe','Pipe sculptée','Fourneau veiné, bague en laiton et embout noir.'],
        ['smallbarrel','Tonnelet du quai','Douelles verticales, trois cerclages rivetés et repère rouge.'],
        ['rumbarrel','Fût de rhum','Bois sombre, brides de bronze et marque au pochoir.'],
        ['daveykey','Clé du coffre','Vert-de-gris, filets d’or et losanges sur la tige.'],
        ['keynormal','Clé de la cale','Bronze brossé et bagues autour du fût.'],
    ],
    'Musique': [
        ['teagueguitar','Guitare de Teague','Rosace à huit pétales, quatre cordes imprimées et frettes claires.'],
        ['harp','Harpe de salon','Pilier fleuri, cordes dorées et bâti en bois verni.'],
        ['trumpet','Trompette','Laiton satiné, bagues claires et poignée de cuir rouge.'],
    ],
    'Équipement': [
        ['hatbicorner','Bicorne','Cocarde plissée et double galon sur fond de toile.'],
        ['hatbigpirate','Grand chapeau pirate','Cuir brun et galon raccourci entre deux boutons de laiton.'],
        ['hatnorrington','Tricorne de Norrington','Fleur en fil d’or sous la bordure blanche du moule.'],
        ['hattricorner','Tricorne marin','Ancre et passementerie sur le revers.'],
        ['hookhand','Crochet','Manche émaillé, virole en laiton et griffe à deux tons.'],
        ['goldweapons_1','Trident doré','Sertissage turquoise, hampe vert de mer et bagues dorées.'],
        ['swordnorrington','Sabre de Norrington','Gouttière bleutée, rose gravée et garde dorée.'],
        ['dagger','Dague','Acier à deux tons et poignée de cuir cerclée.'],
        ['guardspear','Lance de la garde','Fût veiné, ligature claire et pointe à facettes.'],
        ['crossbow','Arbalète','Incrustations ivoire, ligatures et étrier en acier.'],
    ],
    'Arts de la table': [
        ['goldcup','Calice émaillé','Émail vert et losanges sertis sur fond doré.'],
        ['gobletwood','Coupe de marin','Médaillon à l’ancre et bois de fil.'],
        ['woodenglass','Coupe de taverne','Bois tourné et large bande rouge brodée.'],
        ['teapot','Théière de Delft','Faïence ivoire, fleuron cobalt et couvercle bleu.'],
        ['mug','Tasse de Delft','Fleur au pinceau et filets bleus assortis à la théière.'],
        ['smallbowl','Écuelle','Bordure de losanges bleus et points ocre.'],
        ['cup','Chope de quart','Émail vert et ancre blanche sur étain.'],
        ['pan','Poêle du bord','Fonte brunie et poignée en bois rivetée.'],
        ['chickenleg','Pilon rôti','Os ivoire, peau rôtie et quatre marques de gril.'],
        ['apple','Pomme','Peau rouge ponctuée de jaune, feuille nervurée et tige brune.'],
        ['carrot','Carotte','Orange strié et fanes vertes à nervure claire.'],
    ],
    'Mobilier': [
        ['tableround','Guéridon de navigation','Rose des vents marquetée sur le plateau circulaire.'],
        ['tablesquare','Table de la cabine','Chemin de table en toile verte sur plateau à lames.'],
        ['chair','Chaise de cabine','Bois veiné, cuir rouge surpiqué et ferrures de laiton.'],
        ['candlestick','Bougeoir','Bagues de bronze et poignée en émail à losanges.'],
        ['ladder','Échelle de cale','Montants en bois de fil et attaches à chaque traverse.'],
    ],
    'Atelier': [
        ['oilcan_1','Burette','Réservoir laqué rouge et goutte noire sur fond ivoire.'],
        ['tools_0','Brosse de pont','Dos en bois cerclé et manche ligaturé.'],
        ['tools_1','Clé plate','Acier vieilli et poignée de cuir rivetée.'],
        ['tools_2','Marteau à panne','Manche de bois, œillet et tranche polie.'],
        ['tools_3','Marteau de précision','Poignée bordeaux et virole de laiton.'],
        ['tools_4','Hachette','Tranchant clair, double rivet et manche de bois gainé de cuir.'],
        ['tools_5','Clé à fourche','Acier gris et poignée verte à rivets dorés.'],
        ['tools_6','Clé à œil','Anneau en acier et poignée rouge à losanges.'],
        ['tools_7','Tournevis','Lame satinée, virole en laiton et manche cannelé.'],
    ],
}
const models = JSON.parse(fs.readFileSync(path.join(out,'measurements.json')))
const approved = JSON.parse(fs.readFileSync(path.resolve(__dirname,'../assets/print-lab/approved.json')))
const items = Object.entries(groups).flatMap(([group, entries]) => entries.map(([name, title, caption]) => {
    const m = models.find(model => model.name === name)
    const hash = createHash('sha256')
    for (const file of ['models/'+name+'.json', 'prints/'+name+'.png', 'prints/'+name+'-depth.png'])
        hash.update(fs.readFileSync(path.join(out, file)))
    for (const view of ['0a', '0b', '1a', '1b']) {
        const image = fs.statSync(path.join(out, 'shots', name+'-'+view+'.png'))
        if (!image.size) throw Error(name+' has an empty render')
    }
    const revision=hash.digest('hex')
    const proof=JSON.parse(fs.readFileSync(path.join(out,'game',name+'.json')))
    if(proof.revision!==revision || proof.shots.length!==4)throw Error('Refresh in-game proofs for '+name)
    for (const [i,v] of ['0-a','0-b','1-a','1-b'].entries()) {
        const png=fs.readFileSync(path.join(out,'game',name+'-'+v+'.png'))
        if(createHash('sha256').update(png).digest('hex')!==proof.shots[i])throw Error('Stale game capture '+name+' '+v)
    }
    return {group, name, title, caption, revision, approved:approved[name]===revision,
        shader:proof.shader, stride:proof.stride, key:m.key, path:m.path,
        axes:m.axes, batch:m.batch, bounds:m.bounds, mask:m.constants[24]<0?'Parois':m.constants[22]?'Face visible':'Traversant'}
}))
const template = fs.readFileSync(path.join(__dirname, 'print_review.html'), 'utf8')
fs.writeFileSync(path.join(out, 'index.html'), template.replace('/*MODELS*/[]', JSON.stringify(items)))
console.log(items.length+' pieces in '+out)

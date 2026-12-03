
import requests
from urllib.parse import quote


PUBCHEM_URL = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
)

CHEMBL_URL = (
    "https://www.ebi.ac.uk/chembl/api/data"
)


def get_pubchem_data(name):

    properties = (
        "MolecularFormula,MolecularWeight,"
        "InChIKey,SMILES"
    )

    url = (
        f"{PUBCHEM_URL}/compound/name/"
        f"{quote(name, safe='')}/"
        f"property/{properties}/JSON"
    )

    response = requests.get(url, timeout=30)

    if response.status_code == 404:
        return None

    response.raise_for_status()

    records = response.json().get(
        "PropertyTable", {}
    ).get("Properties", [])

    if len(records) != 1:
        return None

    record = records[0]

    return {
        "pubchem_cid": record.get("CID"),
        "formula": record.get("MolecularFormula"),
        "molecular_weight": record.get("MolecularWeight"),
        "inchikey": record.get("InChIKey"),
        "smiles": record.get("SMILES"),
        "source_url": (
            "https://pubchem.ncbi.nlm.nih.gov/compound/"
            f"{record.get('CID')}"
        )
    }


def get_chembl_data(name):

    response = requests.get(
        f"{CHEMBL_URL}/molecule/search.json",
        params={"q": name, "limit": 20},
        timeout=30
    )

    response.raise_for_status()

    matches = []

    for molecule in response.json().get("molecules", []):

        names = {
            str(molecule.get("pref_name") or "").lower()
        }

        for synonym in molecule.get(
            "molecule_synonyms", []
        ) or []:

            names.add(
                str(synonym.get("molecule_synonym") or "").lower()
            )

        if name.lower().strip() in names:
            matches.append(molecule)

    if len(matches) != 1:
        return None

    molecule = matches[0]

    properties = molecule.get("molecule_properties") or {}
    structures = molecule.get("molecule_structures") or {}

    return {
        "chembl_id": molecule.get("molecule_chembl_id"),
        "preferred_name": molecule.get("pref_name"),
        "molecule_type": molecule.get("molecule_type"),
        "molecular_weight": properties.get("full_mwt"),
        "max_phase": molecule.get("max_phase"),
        "inchikey": structures.get("standard_inchi_key"),
        "source_url": (
            "https://www.ebi.ac.uk/chembl/explore/compound/"
            f"{molecule.get('molecule_chembl_id')}"
        )
    }



def classify_modality(chembl_data):

    if not chembl_data:
        return "unknown"

    molecule_type = str(
        chembl_data.get("molecule_type") or ""
    ).strip().lower()

    modality_map = {
        "small molecule": "small_molecule",
        "antibody": "antibody",
        "protein": "protein",
        "peptide": "peptide",
        "oligonucleotide": "oligonucleotide",
        "oligosaccharide": "oligosaccharide",
        "cell": "cell_therapy",
        "gene": "gene_therapy",
        "enzyme": "enzyme",
        "vaccine": "vaccine"
    }

    return modality_map.get(
        molecule_type,
        "unknown"
    )



if __name__ == "__main__":

    name = "baxdrostat"

    print("PubChem:", get_pubchem_data(name))
    print("ChEMBL:", get_chembl_data(name))

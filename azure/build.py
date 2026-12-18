"""Build an ARM template targeting an existing ADF and lake."""
import json
from pathlib import Path

base = Path(__file__).parent
resources = []
params = {k:{"type":"string"} for k in ("factory","storage","databricksLink","notebookPath")}
def param(k):
    return f"[parameters('{k}')]"

def resource(kind,name,props,deps=()):
    resources.append(dict(type="Microsoft.DataFactory/factories/"+kind,
        apiVersion="2018-06-01", name="[concat(parameters('factory'),'/"+name+"')]",
        properties=props,dependsOn=[
            f"[resourceId('Microsoft.DataFactory/factories/{t}', parameters('factory'), '{n}')]"
            for t,n in deps]))

def link(name):
    return dict(type="LinkedServiceReference",referenceName=name)

resource("linkedservices","TokyoLake",dict(type="AzureBlobFS",typeProperties=dict(
    url="[concat('https://',parameters('storage'),'.dfs.core.windows.net')]")))
for name,kind,folder,suffix in [("TokyoExcel","Excel","landing",".xlsx"),("TokyoCsv","DelimitedText","bronze",".csv")]:
    props=dict(firstRowAsHeader=True,location=dict(type="AzureBlobFSLocation",fileSystem="olympics",
        folderPath=folder,fileName=dict(type="Expression",value="@concat(dataset().tableName, '"+suffix+"')")))
    if kind=="Excel":
        props["sheetName"]="Details"
    else:
        props.update(columnDelimiter=",",quoteChar='"',escapeChar='"',encodingName="UTF-8")
    resource("datasets",name,dict(type=kind,linkedServiceName=link("TokyoLake"),
        parameters=dict(tableName=dict(type="String")),typeProperties=props),[("linkedservices","TokyoLake")])

def dataset(name,t):
    return [dict(type="DatasetReference",referenceName=name,parameters=dict(tableName=t))]
activities=[]
for t in ("Athletes","Coaches","Teams","EntriesGender","Medals"):
    activities.append(dict(name="Copy"+t,type="Copy",inputs=dataset("TokyoExcel",t),
        outputs=dataset("TokyoCsv",t),typeProperties=dict(
            source=dict(type="ExcelSource",storeSettings=dict(type="AzureBlobFSReadSettings")),
            sink=dict(type="DelimitedTextSink",storeSettings=dict(type="AzureBlobFSWriteSettings"),
                      formatSettings=dict(type="DelimitedTextWriteSettings",quoteAllText=True,fileExtension=".csv")))))
activities.append(dict(name="Transform",type="DatabricksNotebook",
    linkedServiceName=link(param("databricksLink")),
    dependsOn=[dict(activity=a["name"],dependencyConditions=["Succeeded"]) for a in activities],
    typeProperties=dict(notebookPath=param("notebookPath"),baseParameters=dict(storage=param("storage"), run_id=dict(type="Expression", value="@pipeline().RunId")))))
resource("pipelines","TokyoOlympics",dict(concurrency=1,activities=activities),
         [("datasets","TokyoExcel"),("datasets","TokyoCsv")])
template={"$schema":"https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
          "contentVersion":"1.0.0.0","parameters":params,"resources":resources}
(base/"adf.json").write_text(json.dumps(template,indent=2))

# Derive the interactive notebook from the same source used by ADF.
chapters = [
    "Connect to ADLS Gen2\n\nConfigure the external location with sql/databricks_setup.sql. Run this cell, then enter your account name in the storage widget.",
    "Define the storage path and expected schemas",
    "Profile and clean the five datasets\n\nRemove exact duplicates only in Athletes and Coaches. A blank coach event remains null. Validate the counts against the source snapshot.",
    "Reconcile entries and medals\n\nCheck that every roster discipline appears in EntriesGender, then validate delegation keys and source totals.",
    "Publish and verify Parquet\n\nThis step overwrites five project folders. Run sql/synapse_validation.sql in Synapse after the readback succeeds."
]
cells = []
source = (base/"transform.py").read_text(encoding="utf8")
parts = source.removeprefix("# Databricks notebook source").split("# COMMAND ----------")
for i, (chapter, code) in enumerate(zip(chapters, parts, strict=True)):
    cells.extend([
        dict(cell_type="markdown", id=f"chapter-{i}", metadata={}, source=f"## {i+1}. {chapter}"),
        dict(cell_type="code", id=f"step-{i}", metadata={}, execution_count=None,
             outputs=[], source=code.strip())
    ])
notebook = dict(nbformat=4, nbformat_minor=5, cells=cells,
                metadata={"kernelspec":dict(name="python3", display_name="Python 3", language="python")})
dest = base.parent/"notebooks"/"olympic_transformation.ipynb"
dest.parent.mkdir(exist_ok=True)
dest.write_text(json.dumps(notebook,ensure_ascii=False,indent=2),encoding="utf8")

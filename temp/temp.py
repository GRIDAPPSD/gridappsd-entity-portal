from cimgraph.databases.gridappsd import GridappsdConnection
from cimgraph.databases.blazegraph import BlazegraphConnection
import cimgraph.data_profile.cimhub_2023 as cim
import os
from cimgraph.models import FeederModel, DistributedArea
import json
from uuid import UUID
from cimgraph import utils

os.environ['CIMG_CIM_PROFILE'] = 'cimhub_2023'
os.environ['CIMG_URL'] = 'http://host.docker.internal:8889/bigdata/namespace/kb/sparql'
#os.environ['CIMG_URL'] = 'http://blazegraph:8080/bigdata/namespace/kb/sparql'
os.environ["GRIDAPPSD_ADDRESS"] = 'host.docker.internal'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'
os.environ["CIMG_HOST"] = 'host.docker.internal'
os.environ["CIMG_PORT"] = '61613'

#os.environ['CIMG_DATABASE'] = 'powergridmodel'
#os.environ['CIMG_HOST'] = 'host.docker.internal'
#os.environ['CIMG_PORT'] = '61613'
#os.environ['CIMG_USERNAME'] = 'test_app_user'
#os.environ['CIMG_PASSWORD'] = '4Test'
os.environ['CIMG_NAMESPACE'] = 'http://iec.ch/TC57/CIM100#'
os.environ['CIMG_IEC61970_301'] = '8'
#os.environ['CIMG_USE_UNITS'] = 'False'

#feeder_mrid = '49AD8E07-3BF9-A4E2-CB8F-C3722F837B62'
feeder_mrid = 'C1C3E687-6FFD-C753-582B-632A27E28507'

def get_dist_area_from_conn_node(conn_node: cim.ConnectivityNode) -> cim.DistributionArea:
    
    conn_node.pprint()
    for terminal in conn_node.Terminals:
        terminal.pprint()
        
        equipment = terminal.ConductingEquipment
        print(equipment)
        '''if equipment.Location is not None:
            location = equipment.Location
            if location.DistributionArea is not None:
                return location.DistributionArea'''




#database = GridappsdConnection()
database = BlazegraphConnection()


def get_switch_area():

    switch_area_mRID = "79d5a293-17fe-40d4-9eb8-fcfd2ae90457"
    obj = database.get_object(mRID=switch_area_mRID)
    print(obj)




def get_terminal_by_obj():

    conn_node_mRID = "d834035d-44c2-4057-a19d-16f141c502dc"
    obj = database.get_object(mRID=conn_node_mRID)
    database.get_all_edges(obj.graph, cim.Terminal)
    obj.pprint(cim.Terminal)

def get_feeder_by_obj():

    feeder_mRID = "C1C3E687-6FFD-C753-582B-632A27E28507"
    obj = database.get_object(mRID=feeder_mRID)
    obj.pprint(cim.FeederArea)

def get_feeder():

    feeder = cim.Feeder(mRID=feeder_mrid)
    network = FeederModel(connection=database, container=feeder, distributed=True)
    utils.get_all_data(network)
    
    '''network.get_all_edges(cim.FeederArea)
    network.get_all_edges(cim.SwitchArea)
   
    network.get_all_edges(cim.Terminal)
    network.get_all_edges(cim.ConductingEquipment)
    network.get_all_edges(cim.ConnectivityNode)
    network.get_all_edges(cim.Terminal)
    network.get_all_edges(cim.SubSchedulingArea)
    network.get_all_edges(cim.SwitchArea)
    #network.pprint(cim.SwitchArea)
    
    conn_nodes = network.graph[cim.ConnectivityNode].values()
    for node in conn_nodes:
        if node.name =="83":
            print(node)
            for terminal in node.Terminals:
                print(terminal.BoundedSchedulingArea)
    '''


    '''conn_node = network.graph[cim.ConnectivityNode][UUID("d834035d-44c2-4057-a19d-16f141c502dc")]
    print(conn_node)
    for terminal in conn_node.Terminals:
        sub_sch_area = terminal.ConductingEquipment.SubSchedulingArea
        if isinstance(sub_sche_area, cim.SwitchArea):
            print(sub_sch_area.mRID)
            break
        break'''

    '''found_it = False
    for switch_area in network.graph[cim.SwitchArea].values():
        for eq in switch_area.ContainedEquipment:
            if isinstance(eq , cim.ConductingEquipment):
                #print(eq.SubSchedulingArea)
                for terminal in eq.Terminals:
                    if terminal.ConnectivityNode.mRID.upper() == "d834035d-44c2-4057-a19d-16f141c502dc".upper():
                        print(switch_area)
                        print(terminal.ConnectivityNode)
                        found_it = True
            if found_it == True:
                break
        if found_it == True:
            break
    
    if found_it == False:
        print("not found")
    '''

    

        


def get_feeder_by_graph():

    from uuid import UUID
    breaker = network.graph[cim.Breaker][UUID("52de9189-20dc-4c73-bdee-e960fe1f9493")]
    print(breaker.normalOpen)


def get_json():

    v = [{UUID('939ca567-aa3d-4972-aabc-1d0aaf4859fe'): {'mRID': '939ca567-aa3d-4972-aabc-1d0aaf4859fe', 'name': None, 'bPerSection': None}, UUID('cabbc3a1-66f5-4b9c-acb9-476e2389d119'): {'mRID': 'cabbc3a1-66f5-4b9c-acb9-476e2389d119', 'name': None, 'bPerSection': None}, UUID('d6c44ff1-bc60-49d3-9438-dfad1aed0a28'): {'mRID': 'd6c44ff1-bc60-49d3-9438-dfad1aed0a28', 'name': None, 'bPerSection': None}, UUID('3de55d2d-34d3-487e-9d6e-3a4db1e38e47'): {'mRID': '3de55d2d-34d3-487e-9d6e-3a4db1e38e47', 'name': None, 'bPerSection': None}}, {}]
    print(json.dumps(v, default = str))
    

#get_switch_area()
#get_feeder_by_obj()
get_feeder()
#get_terminal_by_obj()
#get_json()

'''
#network = database.get_object(mRID="d834035d-44c2-4057-a19d-16f141c502dc")

#feeder.pprint()
feeder = cim.Feeder(mRID=feeder_mrid)
network = FeederModel(connection=database, container=feeder, distributed=True)

#print(dict(network))
#for switch_area in network.FeederArea.SwitchAreas:
#    switch_area.pprint()


network.get_all_edges(cim.ConnectivityNode)
network.get_all_edges(cim.Terminal)
network.get_all_edges(cim.ConductingEquipment)
network.get_all_edges(cim.SubSchedulingArea)
network.get_all_edges(cim.SwitchArea)
network.get_all_attributes(cim.SwitchArea)
#network.switch_areas[0].pprint()
obj = network.get_object(mRID="79d5a293-17fe-40d4-9eb8-fcfd2ae90457")
obj.pprint()
for boundary in obj.ContainedEquipment:
    boundarys.pprint()

conn_node = network.get_object(mRID="d834035d-44c2-4057-a19d-16f141c502dc")
network.get_all_edges(cim.ConnectivityNode)
network.get_all_edges(cim.Terminal)
network.get_all_edges(cim.ConductingEquipment)
network.get_all_edges(cim.SubSchedulingArea)
#print(dict(conn_node))
#conn_node.get_all_edges(cim.Terminal)
#conn_node.pprint()
#print(type(conn_node.Terminals[0]))

#print(network.get_object(mRID="5b1beeaa-4bf3-4621-9894-c9b0ea55e65a"))

#for terminal in conn_node.Terminals:
#    terminal.SwitchArea.pprint()

network.get_all_edges(cim.ConnectivityNode)
network.get_all_attributes(cim.ConnectivityNode)
network.get_all_edges(cim.ConductingEquipment)
network.get_all_attributes(cim.ConductingEquipment)
network.get_all_edges(cim.Terminal)
network.get_all_attributes(cim.Terminal)

#utils.write_json_ld(network, "ieee123_network.json")



#connectivity_node = network.graph[cim.ConnectivityNode][UUID("d834035d-44c2-4057-a19d-16f141c502dc")]
#connectivity_node.get_all_edges(cim.Terminal)
#connectivity_node.pprint()

#get_dist_area_from_conn_node(conn_node)








#network.pprint(cim.ConnectivityNode, show_empty=True, json_ld=False)
#network.pprint(cim.Terminal, show_empty=True, json_ld=False)
#with open("ieee123_network.json", "w") as json_file:
#    json.dump(network, json_file, indent=4)

#for node in network.graph[cim.ConnectivityNode].values():
#    print(find_shared_coordinates(node))

#{"@id": "2f3ea792-28b8-43e6-a02e-1ebe85d90cb5", "@type": "ConnectivityNode", "name": "110", "ConnectivityNodeContainer": {"@id": "c1c3e687-6ffd-c753-582b-632a27e28507", "@type": "Feeder"}, "TopologicalNode": {"@id": "0fe4013b-8637-4948-b3bc-545f2a322990", "@type": "TopologicalNode"}, "OperationalLimitSet": [{"@id": "43032b68-0956-4f0e-a887-f2db5fc14d0e", "@type": "OperationalLimitSet"}], "Terminals": [{"@id": "9cc7a113-1d96-40b2-8c90-46e77d5c3895", "@type": "Terminal"}, {"@id": "d83bb1fd-cc85-4c80-9d75-f4911572c10d", "@type": "Terminal"}, {"@id": "2c36c728-0ab1-4967-87d2-3b9cac843874", "@type": "Terminal"}]}


#5b1beeaa-4bf3-4621-9894-c9b0ea55e65a
#79d5a293-17fe-40d4-9eb8-fcfd2ae90457
#f4630006-2ffd-42eb-bb4d-246abe009c5b
 
'''
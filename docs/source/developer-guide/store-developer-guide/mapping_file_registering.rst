.. _mapping_file_registering:


Registering new mapping files
=============================

Registering your mapping location in eopf-cpm
---------------------------------------------

To add new mapping in a ``eopf-cpm`` plugin, you can reference a new *entry points* section named **eopf.store.mapping_folder**
in the **setup.cfg** or **pyproject.toml**,

* ``pyproject.toml`` **flit** format::

    [project.entry-points.store.mapping_folder]
    newfoldername = path.to.my.mapping.folder

* ``setup.cfg`` **setuptools** format:
    .. code-block:: toml

        [options.entry_points.eopf.store]
        mapping_folder = "path.to.my.mapping.folder"

You can also copy your mapping in the CPM folder.


Dynamically registering your mapping file
-----------------------------------------

There are two ways to do it:

- Register your mapping via eopf-cpm configuration: use the ``mapping__folder`` parameter in your EOConfiguration to register an additional
  mapping folder:

  .. jupyter-execute::

     import os
     import os.path as osp
     from eopf.config.config import EOConfiguration

     # Define path to your mapping file
     path_to_mapping_tutorial  = osp.abspath(os.path.join(os.getcwd(), 'docs', 'source', 'developer-guide', 'store-developer-guide', 'tutorial_inputs'))
     path_to_mapping_file = osp.join(path_to_mapping_tutorial, 'simple_mapping_file.json')

     import eopf
     EOConfiguration().load_dict({"mapping" : {"folder" : path_to_mapping_tutorial}})


- Create a EOMappingFactory, register your mapping to it and initialize your EODataTreeSafeReader it as *mapping_factory*

  By default, eopf-cpm uses the following default mapping folder: ``eopf/store/mapping``.
  If you don't want to use the default mapping folder, you can use parameter default_mappings

  .. jupyter-execute::

     from eopf.store.mapping_factory import EOPFMappingFactory
     from eopf.store.mapping_manager import EOPFMappingManager
     from eopf import open_datatree
  |

  To register and use your new mapping file, use:

  .. code-block::python

    my_mapping_factory = EOPFMappingFactory(mapping_path=path_to_mapping_file)
    mapping_manager = EOPFMappingManager(my_mapping_factory)
    eop = open_datatree(<product_path>, engine="safe", mapping_manager=mapping_manager)




If you used the EOMappingFactory to register your mapping file, you also have to specify the parameter: mapping_factory=your_mapping_factory

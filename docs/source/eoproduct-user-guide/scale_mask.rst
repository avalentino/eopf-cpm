.. _scale_mask:


------------------------ TODO METTRE AU PROPRE ------------------

Masking: si on a une zone de l'image sans données, cette fonctionnalité va permettre de remplir ces zones avec des valeurs, ce qui va permettre le decoupage en chunkks (les chunks avec uniquement la fill_value ne sont pas utilisés pour le processing)

Scaling: Chargement en mémoire d'integer pour les données, et dès qu'elles ne sont plus en mémoire elles redeviennent des float (car sinon ça prend trop de place mémoire)
---------------------------- --------------------------------------------------------------------


How to handle scaling and masking on an EOProduct
==================================================

EOPF-CPM provide a mechanism that allow users to apply a scaling (i.e., scaling and offsetting) and masking on a EOVariable.

* :py:func:`~eopf.product.EOVariable.scale ` function that performs scaling
* :py:func:`~eopf.product.EOVariable.unscale` function that perform un-scaling
* :py:func:`~eopf.product.EOVariable.mask ` function that performs masking

Scale and mask configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scale and mask configuration is handled through the variable attributes, they are all optional but might be linked together :

* "Fill_Value" : used for masking invalid or missing values. In case of scaling it shall also be scaled.
* "valid_min" : used for masking values that are less than it. In case of scaling it shall also be scaled.
* "valid_max" : used for masking values that are bigger than it. In case of scaling it shall also be scaled.
* "scale_factor" : scaling factor to apply/unapply
* "add_offset" : used for offsetting/unoffsetting after/before applying the scale factor.

The scaling will be applied automatically on the EOVariable if one of the "scale_factor" or "add_offset" attributes are present.
Masking will be applied automatically on the EOVariable if one of "Fill_Value", "valid_min" or "valid_max" attributes are present.
Scaling/unscaling and masking can also be applied manually by the user, via calling the above mentioned methods.


Default behaviour
~~~~~~~~~~~~~~~~~

Default behaviour for EOVariable is to encode and mask data when such attributes are present.
Default behaviour for stores/accessors is to provide an encoded data upon reading and decoded upon writing.
However the user has the capability to change the default behaviour in two ways:
- via the "EOConfiguration", where one can globally turn on or off the scaling and masking via "product__mask_apply" and "product__scale_apply", on by default.
- via mappings, where the user can individually add or remove scaling and masking attributes.
- via the "scale_apply" and "mask_apply" parameter of scaling and masking functions, needs code changes.

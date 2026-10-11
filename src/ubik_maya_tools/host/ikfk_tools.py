"""Explicit workbench actions and session service activation."""


def configure_matching(configuration='internal',controller='',ik_control='',pole_control='',fk_controls=None,joints=None,attribute='ikfk',automatic=True):
    from ..features.ikfk_match import configure_ikfk_matching
    if configuration not in {'internal','external'}:
        raise ValueError('请选择本工程绑定或已有外部绑定。')
    options=dict(controller=controller,attribute=attribute)
    if configuration=='external':
        if not all((controller,ik_control,pole_control,fk_controls,joints)):
            raise ValueError('外部绑定需要切换控制器、IK 控制器、极向量、FK 控制器与绑定关节。')
        options.update(ik_control=ik_control,pole_control=pole_control,fk_controls=fk_controls,joints=joints)
    result=configure_ikfk_matching(**options)
    if automatic:
        from .ikfk_events import start_service
        start_service()
    return result

class UIAction:
    def __init__(self, name: str, style: str = 'primary'):
        self.name = name
        self.style = style


class UIDefinition:
    def __init__(self, name: str, actions: list[UIAction]):
        self.name = name
        self.actions = actions


class EngagementService:
    """
    Defines the UIs and their available actions for each workflow step
    when the business object is an Engagement.
    """

    # Maps step name → list of UIs available at that step
    STEP_UIS: dict[str, list[UIDefinition]] = {
        'start': [
            UIDefinition(
                name='Add Note',
                actions=[
                    UIAction('Save', style='success'),
                    UIAction('Cancel', style='secondary'),
                ],
            ),
            UIDefinition(
                name='Add Reference',
                actions=[
                    UIAction('Save', style='success'),
                    UIAction('Cancel', style='secondary'),
                ],
            ),
        ],
    }

    @classmethod
    def get_uis(cls, step_name: str) -> list[UIDefinition]:
        return cls.STEP_UIS.get(step_name, [])

    @classmethod
    def get_ui_meta_dict(cls) -> dict:
        """Return UI metadata as plain JSON-serialisable dicts."""
        return {
            step_name: [
                {
                    'name': ui.name,
                    'actions': [{'name': a.name, 'style': a.style} for a in ui.actions],
                }
                for ui in uis
            ]
            for step_name, uis in cls.STEP_UIS.items()
        }

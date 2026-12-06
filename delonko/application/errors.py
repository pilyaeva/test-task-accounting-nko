class NotFound(Exception):
    pass


class UnknownCategory(Exception):
    def __init__(self, participant_index: int):
        super().__init__("Неизвестная категория участника")
        self.participant_index = participant_index


class IncompleteReport(Exception):
    pass


class ReportAlreadyApproved(Exception):
    pass

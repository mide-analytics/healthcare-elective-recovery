// fact_cancer - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_cancer.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"tumour_group", type text}, {"fds_told", Int64.Type}, {"fds_within_28", Int64.Type}, {"treated_31", Int64.Type}, {"within_31", Int64.Type}, {"treated_62", Int64.Type}, {"within_62", Int64.Type}}, "en-US")
in
    Typed

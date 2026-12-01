// fact_elective_activity - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_elective_activity.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"site_id", type text}, {"treatment_function", type text}, {"procedure", type text}, {"patient_class", type text}, {"spells", Int64.Type}, {"bads_basket", Int64.Type}, {"value_gbp", Int64.Type}}, "en-US")
in
    Typed
